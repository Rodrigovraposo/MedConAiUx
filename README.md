# MedConAI — interface web (v0.1)

Interface em Django puro (templates, sem React/Vue) para baixar os exames
recebidos pelo Raspberry Pi. Três telas:

- **`/`** — página inicial com logo, Dr. Medina e login.
- **`/exams/`** — lista de exames com busca e filtros. Um exame baixa como `.json`,
  vários baixam juntos num `.zip`, e há o botão "Baixar todos os novos".
- **`/devices/`** — máquinas que já enviaram exames: tipo, ID, quantos exames
  mandaram e se estão online.

Todas as telas têm modo noturno e os idiomas DE (padrão), EN e PT.

## Rodar no computador

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py makemigrations core digestor   # só na primeira vez (ver abaixo)
python manage.py migrate
python manage.py createsuperuser
python manage.py demo_exams                     # opcional: 14 exames de 4 máquinas de mentira
python manage.py runserver
```

O banco SQLite fica em `data/`.

> **Migrations:** o repositório ainda não tem migrations para `core` e `digestor`.
> Sem elas a tabela `RawExam` não existe e a tela de exames dá erro.
> Rode `makemigrations` uma vez e faça commit dos arquivos gerados.

## Rodar no Raspberry Pi 4 com Docker

Precisa do Raspberry Pi OS **64-bit** (a imagem é `linux/arm64`).

```bash
cp .env.example .env        # troque DJANGO_SECRET_KEY e a senha do usuário
docker compose up -d --build
```

A interface fica em `http://<ip-do-pi>:8000`. Na primeira subida o container roda
as migrations e cria o usuário definido em `DJANGO_SUPERUSER_USERNAME`/`PASSWORD`.

- A imagem usa `python:3.14-alpine`, gunicorn (2 workers × 2 threads) e WhiteNoise
  para os arquivos estáticos, sem nginx. O compose limita o container a 256 MB de RAM.
- O banco fica no volume `medconai-data` (`/data` dentro do container). Mantenha-o
  no disco do Pi, nunca numa pasta de rede.
- Para gerar a imagem num Mac com Apple Silicon e copiar para o Pi:
  `docker buildx build --platform linux/arm64 -t medconai:latest --load .`
  e depois `docker save medconai:latest | ssh pi@<ip> docker load`.

## Traduções

Os textos estão em `locale/<idioma>/LC_MESSAGES/django.po`. Depois de editar:

```bash
python manage.py makemessages -l de -l en -l pt   # atualiza os .po com textos novos
python manage.py compilemessages                  # gera os .mo (precisa do gettext)
```

No macOS o gettext vem com `brew install gettext`. Os `.mo` compilados estão no
repositório, então a imagem Docker não precisa do gettext.

## Onde mexer

| O quê | Arquivo |
|---|---|
| Qual JSONField é baixado (`fhir_content` ou `content`) | `DOWNLOAD_FIELD` em `ui/views.py` |
| Como o status é calculado (pronto / convertendo / erro) | `exam_status()` em `ui/views.py` |
| Quando uma máquina conta como online (padrão 15 min) | `MEDCONAI_DEVICE_ONLINE_MINUTES` no `.env` |
| Cores, tema claro/escuro | `ui/static/ui/css/app.css` |
| Logo (SVG inline, muda de cor com o tema) | `ui/templates/ui/logo/` |
| Quando um exame é marcado como baixado | `mark_downloaded()` em `ui/views.py` |

O campo `RawExam.downloaded_at` guarda a hora do primeiro download; um exame
pronto com esse campo vazio aparece como "Novo". A marcação usa `.update()` e não
`.save()`, porque o `save()` do `RawExam` roda a conversão FHIR de novo.
