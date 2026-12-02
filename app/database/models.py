from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'usuarios'
    id = db.Column(db.Integer, primary_key=True)
    usuario = db.Column(db.String(50), unique=True, nullable=False)
    nome = db.Column(db.String(100), nullable=False)
    nome_completo_pessoa = db.Column(db.String(200), nullable=False)
    senha = db.Column(db.String(255), nullable=False)
    tipo = db.Column(db.Enum('Administrador', 'Veterinario', 'Editor', 'Leitor', name='user_type'), nullable=False)
    crmv = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('usuarios.id'))
    updated_by = db.Column(db.Integer, db.ForeignKey('usuarios.id'))

class Species(db.Model):
    __tablename__ = 'species'
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(50), unique=True, nullable=False)
    ativo = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Animal(db.Model):
    __tablename__ = 'animais'
    prontuario = db.Column(db.Integer, primary_key=True)
    nome_animal = db.Column(db.String(100), nullable=False)
    raca = db.Column(db.String(50))
    sexo = db.Column(db.Enum('Macho', 'Fêmea', name='sexo'))
    especie = db.Column(db.String(50))
    species_id = db.Column(db.Integer, db.ForeignKey('species.id'))
    species = db.relationship('Species', backref='animais')
    cor = db.Column(db.String(50))
    data_nascimento = db.Column(db.Date)
    nome_tutor = db.Column(db.String(100), nullable=False)
    cpf = db.Column(db.String(14), unique=True, nullable=False)
    telefone_tutor = db.Column(db.String(20))
    email_tutor = db.Column(db.String(100))
    cep = db.Column(db.String(10))
    estado = db.Column(db.String(2))
    bairro = db.Column(db.String(50))
    rua = db.Column(db.String(100))
    observacoes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('usuarios.id'))
    updated_by = db.Column(db.Integer, db.ForeignKey('usuarios.id'))

class Procedimento(db.Model):
    __tablename__ = 'procedimentos'
    id = db.Column(db.Integer, primary_key=True)
    prontuario_animal = db.Column(db.Integer, db.ForeignKey('animais.prontuario'), nullable=False)
    data_procedimento = db.Column(db.Date, nullable=False)
    queixa = db.Column(db.Text)
    anamnese = db.Column(db.Text)
    remedios = db.Column(db.Text)
    castracao = db.Column(db.Enum('Sim', 'Não', 'Para realizar', 'Castrado', name='castracao'))
    vacinas = db.Column(db.Text)
    peso = db.Column(db.Float)
    observacoes = db.Column(db.Text)
    veterinario_responsavel = db.Column(db.Integer, db.ForeignKey('usuarios.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('usuarios.id'))
    updated_by = db.Column(db.Integer, db.ForeignKey('usuarios.id'))

class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    id = db.Column(db.Integer, primary_key=True)
    table_name = db.Column(db.String(50), nullable=False)
    record_id = db.Column(db.Integer, nullable=False)
    action = db.Column(db.String(10), nullable=False)  # INSERT, UPDATE, DELETE
    old_values = db.Column(db.Text)
    new_values = db.Column(db.Text)
    user_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class VaccineRecord(db.Model):
    __tablename__ = 'vaccine_records'
    id = db.Column(db.Integer, primary_key=True)
    procedimento_id = db.Column(db.Integer, db.ForeignKey('procedimentos.id'), nullable=False)
    vacina = db.Column(db.String(100), nullable=False)
    lote = db.Column(db.String(50))
    fabricante = db.Column(db.String(100))
    data_aplicacao = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Attachment(db.Model):
    __tablename__ = 'attachments'
    id = db.Column(db.Integer, primary_key=True)
    procedimento_id = db.Column(db.Integer, db.ForeignKey('procedimentos.id'))
    animal_id = db.Column(db.Integer, db.ForeignKey('animais.prontuario'))
    filename = db.Column(db.String(255), nullable=False)
    filepath = db.Column(db.String(500), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('usuarios.id'))
