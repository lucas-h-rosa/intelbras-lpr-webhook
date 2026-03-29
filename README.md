# 🚗 Intelbras LPR Webhook

<p align="center">
  <a href="https://github.com/lucas-h-rosa/intelbras-lpr-webhook">
    <img src="https://img.shields.io/badge/GitHub-intelbras--lpr--webhook-181717?style=for-the-badge&logo=github">
  </a>
  <a href="https://www.linkedin.com/in/lucas-hochmann-rosa">
    <img src="https://img.shields.io/badge/LinkedIn-Lucas_Hochmann_Rosa-0A66C2?style=for-the-badge&logo=linkedin">
  </a>
  <a href="docs/LPR.md">
    <img src="https://img.shields.io/badge/Docs-LPR-0369a1?style=for-the-badge&logo=readthedocs">
  </a>
  <a href="#-tecnologias-utilizadas">
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white">
  </a>
  <a href="#-tecnologias-utilizadas">
    <img src="https://img.shields.io/badge/Flask-3.x-000000?style=for-the-badge&logo=flask&logoColor=white">
  </a>
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/Licen%C3%A7a-MIT-2ea44f?style=for-the-badge">
  </a>
</p>

<p align="center">🇧🇷 Português · <a href="README.en.md">🇺🇸 English</a></p>

> Desenvolvi este projeto para consolidar minha experiência com integrações de webhook em ambiente real: recebo leituras LPR de uma câmera Intelbras, persisto os dados em PostgreSQL (com fallback local em SQLite) e exponho um painel web + API REST para acompanhar as entradas em tempo real.

---

## ⚡ Início rápido

```bash
git clone https://github.com/lucas-h-rosa/intelbras-lpr-webhook.git
cd intelbras-lpr-webhook
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env    # edite as variáveis de ambiente
python main.py
```

Detalhes de cada passo nas seções abaixo.

---

## 📌 Visão Geral

O **intelbras-lpr-webhook** recebe eventos `POST` enviados pela função Push de uma câmera Intelbras LPR, valida e deduplica as leituras, salva os metadados e a imagem da captura, e disponibiliza tudo por uma API REST e um dashboard web responsivo (tema claro/escuro).

---

## ✨ Principais Funcionalidades

- Recebimento do webhook LPR (`/NotificationInfo/TollgateInfo` e rotas de compatibilidade Intelbras).
- Persistência em PostgreSQL via SQLAlchemy, com fallback automático para SQLite local quando o PostgreSQL está indisponível.
- Migração automática dos registros locais para o PostgreSQL assim que ele volta a responder.
- Deduplicação de leituras repetidas da mesma placa em uma janela de 30 segundos.
- Armazenamento das imagens de captura em disco, com limpeza automática das mais antigas.
- API REST para consulta do histórico de entradas (`/api/records`) com filtros por placa e período.
- Dashboard web com filtros, tabela em tempo real, preview de imagem e indicador de entradas não lidas.
- Controle de acesso por IP para o dashboard.

---

## 🧭 Sumário

- [Arquitetura](#-arquitetura)
- [Mapa dos Módulos](#-mapa-dos-módulos)
- [Tecnologias utilizadas](#-tecnologias-utilizadas)
- [Como funciona o webhook](#-como-funciona-o-webhook)
- [Regras da construção do projeto](#-regras-da-construção-do-projeto)
- [Requisitos](#-requisitos)
- [Instalação](#-instalação)
- [Configuração de Ambiente](#-configuração-de-ambiente)
- [Execução](#-execução)
- [Endpoints Principais](#-endpoints-principais)
- [Testes Locais Rápidos](#-testes-locais-rápidos)
- [Segurança](#-segurança)
- [Quando parar de funcionar](#-quando-parar-de-funcionar)
- [Avisos](#-avisos)
- [Autor](#-autor)
- [Licença](#-licença)

---

## 🏗️ Arquitetura

```text
intelbras-lpr-webhook/
├── main.py                         # Ponto de entrada: carrega .env, inicializa banco e sobe o servidor
├── requirements.txt
├── .env.example
├── docs/
│   └── LPR.md                      # Referência técnica dos payloads da câmera
├── scripts/
│   └── send_test_plate.py          # Simulador de webhook para testes locais
└── src/
    └── lpr_webhook/
        ├── app.py                  # Application factory (Flask + CORS + blueprints)
        ├── config.py               # Leitura e validação das variáveis de ambiente
        ├── logging_setup.py        # Configuração central de logging
        ├── database.py             # Engine PostgreSQL/SQLite, fallback e migração
        ├── models.py                # Modelo ORM (PlateReading)
        ├── repository.py            # Consultas de leitura sobre o histórico
        ├── network.py                # IP local, IP do cliente e allowlist
        ├── sync.py                    # Thread de sincronização SQLite -> PostgreSQL
        ├── services/
        │   ├── plate_capture.py       # Valida, deduplica e persiste uma leitura
        │   └── image_cleanup.py       # Limpeza de imagens de captura antigas
        ├── routes/
        │   ├── camera.py               # Endpoints chamados pela câmera (webhook)
        │   ├── api.py                   # API REST de consulta (/api/records)
        │   └── web.py                    # Dashboard e favicon
        ├── templates/
        │   └── index.html                # Dashboard web
        └── static/
            ├── camera.png                 # Favicon do painel
            └── captures/                   # Imagens salvas das leituras (execução)
```

### Organização

- **main.py**: bootstrap do serviço — carrega ambiente, inicializa o banco, sobe a thread de sincronização e o servidor Waitress.
- **src/lpr_webhook/app.py**: application factory, monta o Flask com CORS e registra as blueprints.
- **src/lpr_webhook/routes/**: camada HTTP, dividida por responsabilidade (câmera, API, web).
- **src/lpr_webhook/services/**: regras de negócio (captura de leitura, limpeza de imagens).
- **src/lpr_webhook/database.py** + **models.py** + **repository.py**: camada de persistência.

---

## 🧰 Tecnologias utilizadas

**Runtime:** Python 3.10+

**Web:** Flask, Flask-CORS, Waitress (servidor WSGI de produção)

**Persistência:** SQLAlchemy + psycopg2-binary (PostgreSQL), SQLite como fallback local

**Configuração:** python-dotenv

**Frontend:** HTML + Bootstrap 5, sem framework — servido pelo próprio Flask via Jinja

---

## 📡 Como funciona o webhook

A câmera Intelbras usa a função **Push**: ao detectar uma leitura, ela mesma envia um `POST` com o payload em JSON para o endpoint configurado nela — a aplicação atua de forma passiva, apenas recebendo e respondendo `HTTP 200`.

1. `POST /NotificationInfo/TollgateInfo` — evento principal, com os dados da placa, do veículo e (opcionalmente) o snapshot em base64.
2. `POST /NotificationInfo/KeepAlive` e `POST /NotificationInfo/DeviceInfo` — endpoints de compatibilidade que a câmera também chama.

Veja [`docs/LPR.md`](docs/LPR.md) para o detalhamento completo dos payloads, incluindo autenticação HTTP Digest e o modo alternativo Subscribe.

---

## 📐 Regras da construção do projeto

- Identificadores, funções e estrutura de arquivos ficam em inglês.
- Comentários no código ficam em português, reservados para decisões não óbvias — o "porquê", não o "o quê".
- Toda interação com a câmera fica isolada em `src/lpr_webhook/routes/camera.py` e `src/lpr_webhook/services/plate_capture.py`.
- Nenhuma credencial é versionada: `.env` fica de fora do repositório, só `.env.example` é versionado.

---

## ⚙️ Requisitos

- Python >= 3.10
- PostgreSQL ativo e acessível (recomendado em produção)

> Sem PostgreSQL configurado, o sistema inicia em SQLite local automaticamente e migra os registros assim que o PostgreSQL ficar acessível.

---

## 🔧 Instalação

```bash
git clone https://github.com/lucas-h-rosa/intelbras-lpr-webhook.git
cd intelbras-lpr-webhook
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

---

## 🔐 Configuração de Ambiente

Crie `.env` com base em `.env.example`:

```env
DATABASE_URL=
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=intelbras_lpr_webhook
POSTGRES_USER=postgres
POSTGRES_PASSWORD=senha_aqui

WEBHOOK_PORT=8000
WEBHOOK_HOST=127.0.0.1

FRONTEND_ALLOWED_IPS=127.0.0.1,::1
DB_SYNC_INTERVAL_SECONDS=30
```

| Variável | Padrão | Para que serve |
| --- | --- | --- |
| `DATABASE_URL` | - | URL completa do PostgreSQL; se definida, tem prioridade sobre as variáveis `POSTGRES_*` |
| `POSTGRES_HOST` / `POSTGRES_PORT` / `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | - | Credenciais do PostgreSQL |
| `WEBHOOK_PORT` | - | Porta HTTP do servidor. **Obrigatório** |
| `WEBHOOK_HOST` | `127.0.0.1` | Host informativo usado nos logs |
| `FRONTEND_ALLOWED_IPS` | vazio | IPs/redes com acesso ao dashboard, separados por vírgula. Vazio libera todo mundo |
| `DB_SYNC_INTERVAL_SECONDS` | `30` | Intervalo entre tentativas de promover o banco para PostgreSQL |

Importante: não publique o arquivo `.env` com credenciais reais — o `.gitignore` já o ignora.

---

## ▶️ Execução

```bash
python main.py
```

- Dashboard: `http://localhost:WEBHOOK_PORT/`
- API: `http://localhost:WEBHOOK_PORT/api/records`
- Webhook: `http://localhost:WEBHOOK_PORT/NotificationInfo/TollgateInfo`

---

## 📡 Endpoints Principais

| Método | Rota | Descrição |
| ------ | ---- | --------- |
| GET | `/` | Dashboard web de monitoramento |
| POST | `/NotificationInfo/TollgateInfo` | Endpoint principal para eventos da câmera |
| POST | `/NotificationInfo/KeepAlive` | Keep-alive da câmera |
| POST | `/NotificationInfo/DeviceInfo` | Informações do dispositivo |
| GET | `/api/records` | Lista leituras, com filtros `plate`, `start_date` e `end_date` |

Resposta obrigatória ao webhook da câmera:

```json
{"Response":{"Status":0,"Message":"Success"}}
```

---

## 🧪 Testes Locais Rápidos

Para simular entradas da câmera e validar o dashboard sem depender do hardware:

```bash
python scripts/send_test_plate.py
```

---

## 🔒 Segurança

- `FRONTEND_ALLOWED_IPS` restringe o acesso ao dashboard por IP/rede; deixe vazio apenas em ambientes de teste.
- Nenhuma credencial fica hardcoded — tudo vem do `.env`, que nunca é versionado.
- O fallback para SQLite garante que nenhuma leitura seja perdida mesmo com o PostgreSQL fora do ar.

---

## 🧯 Quando parar de funcionar

| Sintoma | Causa provável |
| --- | --- |
| `WEBHOOK_PORT não definido no .env` | Configure a porta no `.env` antes de iniciar |
| Dashboard retorna `Acesso negado` | Seu IP não está em `FRONTEND_ALLOWED_IPS` |
| Leituras não aparecem no dashboard | Confira se a câmera está configurada para enviar Push para `/NotificationInfo/TollgateInfo` na porta correta |
| Banco ativo continua em SQLite | Verifique `POSTGRES_*`/`DATABASE_URL` no `.env` e se o PostgreSQL está acessível; a promoção automática tenta a cada `DB_SYNC_INTERVAL_SECONDS` |

Logs de erro ficam em `logs/erros.log`.

---

## ⚠️ Avisos

Projeto pessoal construído para consolidar experiência prática com integrações de webhook e persistência de dados em ambiente real. Adapte os endpoints e o payload conforme o modelo exato da sua câmera Intelbras — consulte o manual técnico do fabricante em conjunto com [`docs/LPR.md`](docs/LPR.md).

---

## 👨‍💻 Autor

**Lucas Hochmann Rosa** — Desenvolvedor Full Stack

- GitHub: <https://github.com/lucas-h-rosa>
- LinkedIn: <https://www.linkedin.com/in/lucas-hochmann-rosa>

---

## 📄 Licença

Licenciado sob MIT. Você pode usar, modificar e distribuir, mantendo o aviso de copyright e atribuindo crédito a **Lucas Hochmann Rosa**.

---
