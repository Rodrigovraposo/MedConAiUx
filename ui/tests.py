import io
import json
import zipfile

from django.contrib.auth import get_user_model
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from digestor.models import RawExam


def make_exam(**kw):
    data = dict(fullname="Anna Schmidt", sex="female", machine="Hematology analyser",
                machine_id="port 1", content={"a": 1}, fhir_content={"resourceType": "Bundle"},
                type="blood", status="pending")
    data.update(kw)
    # bulk_create skips RawExam.save(), so the FHIR placeholder does not run here.
    return RawExam.objects.bulk_create([RawExam(**data)])[0]


class UiTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("labor", password="s3cret-pass")

    def login(self):
        self.client.login(username="labor", password="s3cret-pass")

    def test_home_is_german_by_default(self):
        r = self.client.get(reverse("ui:home"), HTTP_ACCEPT_LANGUAGE="en-US")
        self.assertContains(r, "Anmelden")

    def test_exams_require_login(self):
        r = self.client.get(reverse("ui:exams"))
        self.assertRedirects(r, reverse("ui:home") + "?next=" + reverse("ui:exams"))

    def test_login_and_list(self):
        make_exam()
        r = self.client.post(reverse("ui:home"), {"username": "labor", "password": "s3cret-pass", "remember": "on"})
        self.assertRedirects(r, reverse("ui:exams"))
        r = self.client.get(reverse("ui:exams"))
        self.assertContains(r, "Anna Schmidt")

    def test_wrong_password_shows_error(self):
        r = self.client.post(reverse("ui:home"), {"username": "labor", "password": "nope"})
        self.assertContains(r, 'role="alert"')

    def test_single_download_is_json_and_marked(self):
        self.login()
        exam = make_exam()
        r = self.client.get(reverse("ui:download_one", args=[exam.pk]))
        self.assertEqual(r["Content-Type"], "application/json; charset=utf-8")
        self.assertEqual(json.loads(r.content), {"resourceType": "Bundle"})
        exam.refresh_from_db()
        self.assertIsNotNone(exam.downloaded_at)
        r = self.client.get(reverse("ui:exams"))
        self.assertEqual(r.context["stats"]["new"], 0)

    def test_several_download_as_zip(self):
        self.login()
        ids = [str(make_exam().pk), str(make_exam(type="urine").pk)]
        r = self.client.post(reverse("ui:download"), {"ids": ids})
        self.assertEqual(r["Content-Type"], "application/zip")
        self.assertEqual(len(zipfile.ZipFile(io.BytesIO(r.content)).namelist()), 2)

    def test_download_all_new(self):
        self.login()
        make_exam(), make_exam(), make_exam(fhir_content=None)
        make_exam(downloaded_at=timezone.now())  # already downloaded: not "new"
        r = self.client.post(reverse("ui:download"), {"scope": "new"})
        self.assertEqual(len(zipfile.ZipFile(io.BytesIO(r.content)).namelist()), 2)
        self.assertFalse(RawExam.objects.filter(fhir_content__isnull=False, downloaded_at__isnull=True).exists())

    def test_first_download_time_is_kept(self):
        self.login()
        first = timezone.now() - timedelta(days=3)
        exam = make_exam(downloaded_at=first)
        self.client.get(reverse("ui:download_one", args=[exam.pk]))
        exam.refresh_from_db()
        self.assertEqual(exam.downloaded_at, first)

    def test_not_ready_exams_cannot_be_downloaded(self):
        self.login()
        exam = make_exam(status="error")
        self.assertEqual(self.client.get(reverse("ui:download_one", args=[exam.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("ui:download"), {"ids": [exam.pk]}).status_code, 400)

    def test_status_filter(self):
        self.login()
        make_exam(fullname="Ready One")
        make_exam(fullname="Broken One", status="error")
        r = self.client.get(reverse("ui:exams"), {"status": "error"})
        self.assertContains(r, "Broken One")
        self.assertNotContains(r, "Ready One")


class DeviceTests(TestCase):
    def setUp(self):
        get_user_model().objects.create_user("labor", password="s3cret-pass")
        self.client.login(username="labor", password="s3cret-pass")

    def test_devices_grouped_with_counts_and_online(self):
        recent = make_exam(machine="Piccolo xpress", machine_id="ETH:6700")
        make_exam(machine="Piccolo xpress", machine_id="ETH:6700", status="error")
        old = make_exam(machine="Sysmex XP-300", machine_id="ETH:5006")
        RawExam.objects.filter(pk=old.pk).update(uploaded_at=timezone.now() - timedelta(hours=2))
        r = self.client.get(reverse("ui:devices"))
        devices = {d["machine"]: d for d in r.context["devices"]}
        self.assertEqual(devices["Piccolo xpress"]["total"], 2)
        self.assertEqual(devices["Piccolo xpress"]["errors"], 1)
        self.assertTrue(devices["Piccolo xpress"]["online"])
        self.assertFalse(devices["Sysmex XP-300"]["online"])
        self.assertEqual(r.context["stats"], {"total": 2, "online": 1, "offline": 1, "exams": 3})
        self.assertEqual(r.context["devices"][0]["machine"], "Piccolo xpress")  # online first
        self.assertContains(r, "ETH:5006")
        self.assertIsNotNone(recent)

    def test_empty_devices_page(self):
        r = self.client.get(reverse("ui:devices"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["devices"], [])
