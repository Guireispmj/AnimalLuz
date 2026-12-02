# CEMAA - Sistema de Gestão Veterinária

Sistema de gestão para clínicas veterinárias públicas, desenvolvido para a Prefeitura Municipal de Juatuba.

## Funcionalidades

### Para Veterinários
- **Cadastro de Animais**: Registro de animais com informações do tutor
- **Consultas**: Registro de consultas e procedimentos
- **Receitas**: Geração de receitas médicas em PDF
- **Histórico**: Visualização de histórico de consultas e receitas por animal (com accordion expansível)
- **Agenda**: Gerenciamento de compromissos e procedimentos agendados

### Para Editores
- **Edição de Animais**: Modificação de dados de animais cadastrados
- **Adoção**: Registro de adoções de animais
- **Agenda**: Visualização e criação de compromissos
- **Relatórios**: Acesso a relatórios do sistema
- **Detalhes do Animal**: Visualização de dados cadastrais e última consulta em modal

### Para Administradores
- **Gerenciamento de Usuários**: Criação e edição de usuários
- **Controle Total**: Acesso a todas as funcionalidades

## Tipos de Usuários

| Tipo | Acesso |
|------|--------|
| Administrador | Todas as funcionalidades |
| Veterinário | Cadastro de consultas, receitas, animais e agenda |
| Editor | Edição de dados, adoção, agenda e relatórios |
| Leitor | Apenas visualização (limitado) |

## Recursos Especiais

### Sistema de Procedimentos
- **Tipos de Procedimento**: Consulta, Castração, Vacinação, Eutanásia, Óbito e outros
- **Popups de Sucesso**: Emojis diferentes para cada tipo de procedimento
- **Castração**: Opção ocultada automaticamente se o animal já for castrado
- **Óbito**: Bloqueia novos procedimentos para o animal

### Gerenciamento de Adoção
- Botão "Adoção" na tabela de animais (Editor)
- Animais adotados são marcados com badge azul "(Adotado)"
- Linha destacada em azul para animais adotados
- Animais mortos (óbito) são marcados com badge vermelho "(Óbito)" e linha acinzentada

### Histórico de Consultas
- Cards colapsáveis/expansíveis com accordion
- Clique no título para ver detalhes completos:
  - Veterinário responsável
  - Data do procedimento
  - Tipo/Queixa
  - Anamnese (histórico e exame físico)
  - Remédios prescritos
  - Castração (status)
  - Vacinas aplicadas
  - Peso do animal
  - Observações

### Detalhes do Animal (Editor)
- Modal popup com dados completos do cadastro
- Última consulta do animal exibida no mesmo modal

## Uso do Sistema

### Login
Acesse o sistema com suas credenciais. Cada usuário tem acesso conforme seu tipo.

### Cadastro de Consulta (Veterinário)
1. Busque o animal pelo número de prontuário ou nome
2. Clique em "Consultar"
3. Preencha os dados da consulta (data, queixa, anamnese, etc.)
4. Clique em "Salvar"
5. O sistema automaticamente salva e permite gerar receita

### Geração de Receita
1. Na página de consulta, clique em "Gerar Receita"
2. Preencha os medicamentos prescritos
3. Clique em "Gerar PDF"
4. O sistema baixará a receita em formato PDF

### Registro de Adoção (Editor)
1. Na lista de animais, clique no botão "Adoção"
2. Preencha os dados do adotante (nome, CPF, telefone, endereço)
3. Clique em "Registrar Adoção"
4. O animal será marcado como adotado no sistema

### Visualização de Histórico (Veterinário)
1. Na página inicial do veterinário, role até "Histórico recente"
2. Clique em "Ver todas as consultas" para expandir
3. Clique em cada card para ver os detalhes completos

## Agenda
- Veterinários veem apenas seus próprios compromissos
- Editores podem ver e atribuir compromissos a qualquer usuário
- Compromissos com mais de 1 dia são excluídos automaticamente

## Requisitos

- Python 3.8+
- Flask
- SQLite

## Instalação

```bash
pip install -r requirements.txt
python app.py
```

## Estrutura do Banco de Dados

### Tabelas Principais
- `usuarios`: Cadastro de usuários do sistema
- `animais`: Cadastro de animais e tutores (inclui campo status: null, adotado, obito)
- `procedimentos`: Consultas e procedimentos realizados
- `adocoes`: Registro de adoções
- `agenda_eventos`: Compromissos na agenda
- `estoque_itens`: Controle de medicamentos
- `species`: Espécies de animais (Cachorro, Gato, etc.)

## Licença

Prefeitura Municipal de Juatuba
