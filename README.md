# Animal Luz · gestão veterinária municipal

> **Da recepção ao relatório gerencial:** prontuário, agenda, tratamentos, estoque e adoção reunidos para dar continuidade ao cuidado animal e visibilidade à gestão.

## Para quem é

Centros municipais de atendimento animal, clínicas públicas, programas de castração, equipes de zoonoses e organizações que precisam substituir fichas e controles isolados por um fluxo integrado.

## Resultados que a solução busca viabilizar

- Localizar rapidamente o histórico completo de cada animal
- Organizar agenda, procedimentos, prescrições e retornos
- Acompanhar medicamentos e materiais disponíveis
- Documentar adoções, castrações e demais etapas do atendimento
- Transformar registros operacionais em relatórios para planejamento

## Escopo demonstrado

A web platform for public veterinary clinics, developed for the Municipality of Juatuba, Brazil. The system centralizes animal records, appointments, prescriptions, adoption workflows, scheduling, inventory, and operational reports.

## Highlights

- Role-based access for administrators, veterinarians, editors, and read-only users
- Animal and guardian registration with complete clinical history
- Veterinary appointments, procedures, vaccinations, and PDF prescriptions
- Adoption, neutering, and deceased-animal workflows
- Team scheduling and medicine inventory management
- Operational reports and geographic data visualization
- Docker-ready deployment with Flask and SQLite

## User Roles

| Role | Main capabilities |
| --- | --- |
| Administrator | User management and full platform access |
| Veterinarian | Animal records, appointments, prescriptions, and scheduling |
| Editor | Record updates, adoptions, scheduling, and reports |
| Reader | Restricted read-only access |

## Technology Stack

- Python 3.8+
- Flask
- SQLite
- HTML, CSS, and JavaScript
- Docker and Docker Compose
- Gunicorn and Nginx

## Local Setup

```bash
pip install -r requirements.txt
python app.py
```

The application stores operational and personal data locally. Database files, uploaded documents, backups, environment files, and other private artifacts are intentionally excluded from version control.

## Docker

```bash
docker compose up --build
```

## Testing

```bash
pytest
```

## Project Context

The user interface remains in Portuguese because the platform was designed for a Brazilian municipal workflow. This repository is published as a portfolio project with production data and credentials removed.

## License

Copyright © 2026 Guireispmj. All rights reserved.

This repository is publicly visible for portfolio purposes only. Copying, modification, redistribution, deployment, or commercial use is prohibited without prior written permission. See [LICENSE](LICENSE).
