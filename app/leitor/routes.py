from flask import render_template, request, redirect, url_for, flash, session
from . import leitor_bp
from app.database.models import Animal, Procedimento, Species
from app import db
from app.utils.decorators import login_required, roles_required

@leitor_bp.route("/leitor")
@login_required
@roles_required('Leitor')
def leitor():
    query = request.args.get("query", "")
    species_filtro = request.args.get("species_id", "")
    
    # Usando SQLAlchemy para buscar estatísticas
    total_animais = Animal.query.count()
    total_consultas = Procedimento.query.count()
    total_aplicacoes = 0  # Placeholder, implementar se necessário
    eventos_pendentes = 0  # Placeholder, implementar se necessário

    # Usando SQLAlchemy para buscar animais
    base_query = Animal.query
    if query:
        base_query = base_query.filter(
            (Animal.nome_animal.like(f"%{query}%")) |
            (Animal.cpf.like(f"%{query}%")) |
            (Animal.nome_tutor.like(f"%{query}%"))
        )
    if species_filtro:
        try:
            species_id = int(species_filtro)
        except ValueError:
            species_id = None
        if species_id:
            base_query = base_query.filter(Animal.species_id == species_id)
    animais = base_query.order_by(Animal.nome_animal).all()

    animais_detalhados = []
    for animal in animais:
        # Última consulta
        ultima_consulta = Procedimento.query.filter_by(prontuario_animal=animal.prontuario).order_by(Procedimento.data_procedimento.desc()).first()
        
        # Últimas aplicações (placeholder)
        ultimas_aplicacoes = []
        
        # Próximo evento (placeholder)
        proximo_evento = None
        
        # Alerta
        alerta = None
        if ultima_consulta and ultima_consulta.castracao == 'Para realizar':
            alerta = "Castração pendente"
        elif proximo_evento and proximo_evento['status'] != 'Concluído':
            alerta = f"Próximo: {proximo_evento['titulo']}"

        animais_detalhados.append({
            'animal': animal,
            'ultima_consulta': ultima_consulta,
            'ultimas_aplicacoes': ultimas_aplicacoes,
            'proximo_evento': proximo_evento,
            'alerta': alerta
        })

    nome_usuario = session.get('usuario_nome', 'Leitor')
    species = Species.query.filter_by(ativo=True).order_by(Species.nome).all()
    return render_template(
        "leitor.html",
        animais=animais_detalhados,
        query=query,
        nome_usuario=nome_usuario,
        total_animais=total_animais,
        total_consultas=total_consultas,
        total_aplicacoes=total_aplicacoes,
        eventos_pendentes=eventos_pendentes,
        species=species,
        species_filtro=species_filtro
    )
