# Documentação Técnica - Sistema CEMAA

## Visão Geral

O **CEMAA (Centro Municipal de Atendimento Animal)** é um sistema de gestão veterinária desenvolvido para a Prefeitura Municipal de Juatuba, Minas Gerais. O sistema gerencia o cadastro de animais, atendimento clínico, procedimentos, adoções, receitas e relatórios.

## Arquitetura do Sistema

### Stack Tecnológico

- **Backend**: Python 3 com Flask
- **Banco de Dados**: SQLite (banco.db)
- **Frontend**: HTML5, CSS3, JavaScript (jQuery)
- **Servidor**: Gunicorn + Nginx (Docker)
- **PDFs**: ReportLab (geração de PDFs)

### Estrutura de Diretórios

```
AnimalLuz/
├── app.py                    # Aplicação principal Flask
├── criar.py                  # Script de criação do banco
├── banco.db                  # Banco de dados SQLite
├── wsgi.py                   # Entry point para produção
├── requirements.txt           # Dependências Python
├── app/
│   └── database/
│       └── models.py         # Modelos SQLAlchemy
├── templates/                # Templates HTML
│   ├── base.html            # Template base
│   ├── login.html          # Login
│   ├── veterinario.html    # Painel Veterinário
│   ├── editor.html         # Painel Editor
│   ├── admin.html          # Painel Administrador
│   ├── leitor.html         # Dashboard/Leitor
│   ├── consultar_animal.html  # Página de consulta
│   ├── gerar_receita.html  # Geração de receitas
│   ├── gerar_adocao.html   # Geração de adoções
│   ├── relatorios.html     # Relatórios
│   ├── agenda.html         # Agenda
│   └── estoque.html        # Controle de estoque
├── static/
│   ├── img/                # Imagens e logos
│   └── fonts/              # Fontes
├── geo_raw/                 # Dados geográficos (mapas)
├── migrations/             # Migrações Alembic
└── scripts/
    └── seed_fake_data.py   # Script de dados de teste
```

## Modelos de Dados

### Tabelas Principais

#### 1. `usuarios`
- `id`: ID único
- `usuario`: Nome de usuário
- `nome`: Nome completo
- `nome_completo_pessoa`: Nome completo
- `senha`: Hash da senha
- `tipo`: Tipo de usuário (Administrador, Veterinario, Editor, Leitor)
- `crmv`: Registro CRMV (veterinários)

#### 2. `animais`
- `prontuario`: Número do prontuário
- `nome_animal`: Nome do animal
- `raca`: Raça
- `sexo`: Macho/Fêmea
- `especie`: Espécie
- `cor`: Cor
- `data_nascimento`: Data de nascimento
- `nome_tutor`: Nome do tutor/responsável
- `cpf`: CPF do tutor
- `telefone_tutor`: Telefone do tutor
- `email_tutor`: Email do tutor
- `cep`, `estado`, `bairro`, `rua`: Endereço
- `status`: Status (ativo, adotado, obito)
- `castrado`: Se já foi castrado

#### 3. `procedimentos`
- `id`: ID único
- `prontuario_animal`: FK para animais
- `data_procedimento`: Data do atendimento
- `tipo_consulta`: Tipo (clinica, castracao, eutanasia, obito, vacinacao, cirurgia, consulta_denuncia)
- `queixa`: Queixa principal
- `anamnese`: Histórico e observações
- `remedios`: Medicamentos receitados
- `castracao`: Status da castração
- `vacinas`: Vacinas aplicadas
- `peso`: Peso do animal
- `observacoes`: Observações gerais
- `veterinario_responsavel`: FK para usuários

#### 4. `adocoes`
- `id`: ID único
- `prontuario_animal`: FK para animais
- `nome_adotante`: Nome do adotante
- `cpf_adotante`: CPF do adotante
- `telefone`: Telefone
- `endereco`: Endereço
- `data_adocao`: Data da adoção
- `responsavel_id`: Usuário que registrou

#### 5. `adocoes`
- `id`: ID único
- `prontuario_animal`: FK para animais
- `nome_adotante`: Nome do adotante
- `cpf_adotante`: CPF do adotante
- `telefone`: Telefone
- `endereco`: Endereço
- `data_adocao`: Data da adoção
- `responsavel_id`: Usuário que registrou
- `observacoes`: Observações

#### 6. `vaccine_records`
- `id`: ID único
- `procedimento_id`: FK para procedimentos
- `vacina`: Nome da vacina
- `lote`: Número do lote
- `fabricante`: Fabricante
- `data_aplicacao`: Data de aplicação

#### 7. `attachments`
- `id`: ID único
- `procedimento_id`: FK para procedimentos
- `animal_id`: FK para animais
- `filename`: Nome do arquivo
- `filepath`: Caminho do arquivo

#### 8. `audit_logs`
- `id`: ID único
- `table_name`: Nome da tabela
- `record_id`: ID do registro
- `action`: Ação (INSERT, UPDATE, DELETE)
- `old_values`: Valores antigos
- `new_values`: Valores novos

#### 9. `species`
- `id`: ID único
- `nome`: Nome da espécie
- `ativo`: Se está ativa

## Tipos de Usuários e Permissões

| Tipo | Permissões |
|------|------------|
| **Administrador** | Acesso completo ao sistema |
| **Veterinário** | Cadastro de animais, consultas, receitas, visualizar dashboard |
| **Editor** | Cadastro de animais, editar dados, gerar adoções |
| **Leitor** | Apenas visualização (dashboard) |

## Funcionalidades do Sistema

### 1. Autenticação
- Login com usuário/senha
- Tipos de usuário: Administrador, Veterinário, Editor, Leitor
- Sessão com Flask

### 2. Cadastro de Animais
- Registro de novos animais
- Campos: nome, espécie, raça, sexo, cor, data nascimento
- Dados do tutor: nome, CPF, telefone, email, endereço
- Geração automática de prontuário

### 3. Tipos de Procedimento

| Tipo | Descrição | Campos Específicos |
|------|-----------|-------------------|
| **Clínica** | Consulta geral | Queixa, anamnese, remédios, vacinas, peso |
| **Castração** | Procedimento cirúrgico | Avaliação clínica, medicamentos, intercorrências |
| **Vacinação** | Aplicação de vacinas | Tipo, fabricante/lote, revacinação |
| **Cirurgia** | Procedimentos cirúrgicos | Diagnóstico, descrição, anestesia, risco |
| **Eutanásia** | Eutanásia legal | Justificativa, método, termo consentimento |
| **Óbito** | Registro de morte | Data, causa, destinação do corpo |
| **Denúncia** | Consulta de denúncia | Tipo denúncia, condição corporal, parecer |

### 4. Geração de Receitas
- Cadastro de medicamentos
- Dosagem, frequência, duração
- Geração de PDF com logo CEMAA

### 5. Geração de Adoções
- Registro de adoção
- Dados do adotante
- Atualiza automaticamente o tutor do animal

### 6. Dashboard / Leitor
- Visão geral de atendimentos
- Gráficos por espécie, tipo, bairro
- Mapa de atendimentos por bairro (Leaflet)

### 7. Relatórios
- Estatísticas gerais
- Relatórios por período

### 8. Agenda
- Agenda de atendimentos

### 9. Estoque
- Controle de estoque (implementação básica)

## Rotas Principais

| Rota | Método | Descrição |
|------|--------|-----------|
| `/` | GET | Redireciona para login |
| `/login` | GET/POST | Login |
| `/logout` | GET | Logout |
| `/veterinario` | GET | Painel Veterinário |
| `/editor` | GET | Painel Editor |
| `/admin` | GET | Painel Administrador |
| `/leitor` | GET | Dashboard |
| `/animal/<prontuario>` | GET/POST | Cadastrar animal |
| `/consultar_animal/<prontuario>` | GET/POST | Consultar animal |
| `/consultas_anteriores/<prontuario>` | GET | Histórico de consultas |
| `/gerar_receita_form/<prontuario>` | GET | Formulário de receita |
| `/gerar_receita_pdf/<prontuario>` | POST | Gera PDF da receita |
| `/animal/<prontuario>/adocao` | GET/POST | Geração de adoção |
| `/animal/<prontuario>/editar` | GET/POST | Editar animal |
| `/relatorios` | GET | Relatórios |
| `/agenda` | GET/POST | Agenda |
| `/estoque` | GET/POST | Estoque |

## Configuração de Ambiente

### Variáveis de Ambiente

```bash
DATABASE_PATH=banco.db
SECRET_KEY=chave_secreta
```

### Executando em Desenvolvimento

```bash
pip install -r requirements.txt
python app.py
```

### Executando com Docker

```bash
docker-compose up --build
```

## Integração com Mapas

O sistema utiliza Leaflet.js para visualização de mapas de atendimentos por bairro:
- Dados geográficos em GeoJSON
- Coordenadas de Juatuba/MG
- Visualização de densidade de atendimentos

## Geração de PDFs

O sistema utiliza ReportLab para geração de PDFs:
- Receitas médicas
- Documentos de adoção
- Logomarca CEMAA

## Padrões de Código

- Flask com rotas em app.py
- SQLite com sqlite3
- Templates Jinja2
- CSS inline nos templates
- JavaScript inline nos templates
- Cores por tipo de procedimento:
  - Clínica: #3498db (azul)
  - Cirurgia: #e67e22 (laranja)
  - Vacinação: #27ae60 (verde)
  - Castração: #9b59b6 (roxo)
  - Eutanásia: #7f8c8d (cinza)
  - Óbito: #c0392b (vermelho)
  - Denúncia: #8e44ad (roxo)

## Histórico de Alterações Recentes

1. Alteração de "Animal Luz" para "CEMAA"
2. Separação de formulários Eutanásia e Óbito
3. Atualização de tutor ao registrar adoção
4. Botões simplificados na página de consulta
5. Dashboard com mapas de bairros

## Contato e Suporte

Sistema desenvolvido para a Prefeitura Municipal de Juatuba - MG
