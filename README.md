# Energy Monitor Backend

Estrutura inicial da API do projeto PIBIC para coleta e processamento de medições de qualidade de energia.

## Tecnologias

- Python 3.12
- FastAPI
- PostgreSQL
- SQLAlchemy assíncrono
- Alembic
- Docker Compose
- Pytest

## Executar o projeto

Crie o arquivo de ambiente:

```bash
cp .env.example .env
```

Suba a API e o PostgreSQL:

```bash
docker compose up --build
```

Acesse:

- API: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/api/v1/health`
- Banco de dados: `http://localhost:8000/api/v1/health/database`

## Testar

```bash
docker compose exec api pytest
```

## Verificar o código

```bash
docker compose exec api ruff check .
```

## Migrações

Depois de criar ou alterar modelos SQLAlchemy:

```bash
docker compose exec api alembic revision --autogenerate -m "cria tabelas iniciais"
docker compose exec api alembic upgrade head
```

## Estrutura

```text
app/
├── api/             # Rotas e versões da API
├── core/            # Configurações globais
├── db/              # Engine, sessões e classe-base
├── models/          # Modelos SQLAlchemy
├── repositories/    # Acesso e consultas ao banco
├── schemas/         # Contratos Pydantic
├── services/        # Regras de negócio
└── main.py           # Inicialização da aplicação
```

## Próxima implementação

Criar os modelos `Device` e `Measurement` e o endpoint:

```http
POST /api/v1/measurements
```
