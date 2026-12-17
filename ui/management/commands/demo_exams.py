"""
python manage.py demo_exams [--count 14] [--clear]

Fills the database with made-up exams so the interface can be tried
without the digestor. The machines match the simulated lab (Sysmex XP-300,
Piccolo xpress, Lumiratek, cobas b 101). Only the Piccolo xpress gets a
recent exam, so it shows as online on the machines page.

Uses bulk_create, so RawExam.save() (and the FHIR placeholder) is not run;
each row gets its final state directly.
"""

import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from digestor.models import RawExam

# (machine, machine_id, exam type, result generator)
def _cbc():
    return [
        {"code": "WBC", "value": round(random.uniform(4.0, 10.5), 1), "unit": "10^3/uL"},
        {"code": "RBC", "value": round(random.uniform(4.0, 5.8), 2), "unit": "10^6/uL"},
        {"code": "HGB", "value": round(random.uniform(11.5, 17.0), 1), "unit": "g/dL"},
        {"code": "HCT", "value": round(random.uniform(36, 50), 1), "unit": "%"},
        {"code": "PLT", "value": random.randint(150, 400), "unit": "10^3/uL"},
    ]


def _chemistry():
    return [
        {"code": "GLU", "value": random.randint(70, 140), "unit": "mg/dL"},
        {"code": "CREA", "value": round(random.uniform(0.6, 1.3), 2), "unit": "mg/dL"},
        {"code": "BUN", "value": random.randint(7, 22), "unit": "mg/dL"},
        {"code": "ALT", "value": random.randint(10, 50), "unit": "U/L"},
        {"code": "AST", "value": random.randint(10, 45), "unit": "U/L"},
        {"code": "ALB", "value": round(random.uniform(3.5, 5.0), 1), "unit": "g/dL"},
    ]


def _urine():
    return [
        {"code": "pH", "value": round(random.uniform(5.0, 8.0), 1)},
        {"code": "SG", "value": round(random.uniform(1.005, 1.030), 3)},
        {"code": "PRO", "value": random.choice(["neg", "neg", "trace", "+"])},
        {"code": "GLU", "value": random.choice(["neg", "neg", "+"])},
        {"code": "LEU", "value": random.choice(["neg", "trace", "+"])},
    ]


def _hba1c():
    return [
        {"code": "HbA1c", "value": round(random.uniform(4.8, 8.5), 1), "unit": "%"},
        {"code": "HbA1c-IFCC", "value": random.randint(29, 69), "unit": "mmol/mol"},
    ]


MACHINES = {
    "sysmex": ("Sysmex XP-300", "ETH:5006", "blood", "Complete blood count", _cbc),
    "piccolo": ("Piccolo xpress", "ETH:6700", "blood", "BioChemistry Panel Plus", _chemistry),
    "lumiratek": ("Lumiratek", "ETH:6800", "urine", "Urinalysis strip", _urine),
    "cobas": ("cobas b 101", "ETH:6900", "blood", "HbA1c", _hba1c),
}
# Order of the exams, newest first. Index 0 is the only recent one (Piccolo -> online).
ORDER = ["piccolo", "sysmex", "lumiratek", "piccolo", "cobas", "sysmex", "piccolo",
         "lumiratek", "sysmex", "cobas", "piccolo", "sysmex", "lumiratek", "piccolo"]

NAMES = [("Anna Schmidt", "female"), ("Lukas Weber", "male"), ("Maria Silva", "female"),
         ("João Pereira", "male"), ("Emma Fischer", "female"), ("Paul Wagner", "male"),
         ("Clara Becker", "female"), ("Rafael Souza", "male"), ("Mia Hoffmann", "female"),
         ("Leon Schulz", "male")]


class Command(BaseCommand):
    help = "Create made-up exams (and machines) to try the interface."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=14)
        parser.add_argument("--clear", action="store_true", help="Delete every RawExam first.")

    def handle(self, *args, count, clear, **options):
        if clear:
            deleted, _ = RawExam.objects.all().delete()
            self.stdout.write(f"Deleted {deleted} exams.")
        now = timezone.now()
        exams, states = [], []
        for i in range(count):
            machine, machine_id, kind, panel, results = MACHINES[ORDER[i % len(ORDER)]]
            name, sex = NAMES[i % len(NAMES)]
            sample_id = f"S{random.randint(100000, 999999)}"
            content = {
                "sample_id": sample_id,
                "patient": {"name": name, "sex": sex},
                "analyser": {"model": machine, "id": machine_id},
                "panel": panel,
                "results": results(),
            }
            state = "error" if i == 4 else "converting" if i == 2 else "ready"
            states.append(state)
            exams.append(RawExam(
                fullname=name,
                sex=sex,
                machine=machine,
                machine_id=machine_id,
                content=content,
                status="error" if state == "error" else "pending",
                fhir_content=None if state != "ready" else {
                    "resourceType": "Bundle", "type": "collection", "placeholder": True, "entry": content,
                },
                type=kind,
            ))
        created = RawExam.objects.bulk_create(exams)
        # uploaded_at is auto_now_add, so set the dates afterwards.
        for i, exam in enumerate(created):
            if i == 0:
                received = now - timedelta(minutes=random.randint(1, 4))
            else:
                received = now - timedelta(minutes=25 + 9 * i + random.randint(0, 5), days=i // 6)
            # The older ready exams count as already downloaded, so "New" and "Downloaded" both show.
            downloaded = received + timedelta(minutes=10) if i >= 8 and states[i] == "ready" else None
            RawExam.objects.filter(pk=exam.pk).update(uploaded_at=received, downloaded_at=downloaded)
        self.stdout.write(self.style.SUCCESS(
            f"Created {len(created)} demo exams from {len({MACHINES[k][0] for k in ORDER[:count]})} machines."
        ))
