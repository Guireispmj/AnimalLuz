#!/usr/bin/env python3
"""
Script para formatar CPFs no banco de dados para o padrão xxx.xxx.xxx-xx
Execute: python scripts/formatar_cpfs.py
"""

import sqlite3
import os

def formatar_cpf(cpf):
    """Formata CPF para o padrão xxx.xxx.xxx-xx"""
    if not cpf:
        return cpf
    
    # Remove tudo que não é número
    cpf_limpo = ''.join(filter(str.isdigit, str(cpf)))
    
    # Se já estiver vazio ou não tiver 11 dígitos, mantém original
    if not cpf_limpo or len(cpf_limpo) != 11:
        return cpf
    
    # Aplica formatação
    return f"{cpf_limpo[:3]}.{cpf_limpo[3:6]}.{cpf_limpo[6:9]}-{cpf_limpo[9:]}"

def main():
    # caminho do banco de dados
    db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'banco.db')
    
    if not os.path.exists(db_path):
        print(f"Banco de dados não encontrado: {db_path}")
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Atualizar CPFs na tabela animais (cpf do tutor)
    print("Atualizando CPFs na tabela animais...")
    cursor.execute("SELECT prontuario, cpf FROM animais WHERE cpf IS NOT NULL AND cpf != ''")
    animais = cursor.fetchall()
    
    atualizados = 0
    for prontuario, cpf in animais:
        cpf_formatado = formatar_cpf(cpf)
        # Verificar se o CPF precisa ser atualizado (se tem 11 dígitos sem formatação)
        cpf_limpo = ''.join(filter(str.isdigit, str(cpf)))
        if len(cpf_limpo) == 11 and cpf != cpf_formatado:
            cursor.execute("UPDATE animais SET cpf = ? WHERE prontuario = ?", (cpf_formatado, prontuario))
            atualizados += 1
            print(f"  Atualizado: Prontuário {prontuario} - {cpf} -> {cpf_formatado}")
    
    print(f"Total de CPFs de animais atualizados: {atualizados}")
    
    # Atualizar CPFs na tabela adocoes (cpf do adotante)
    print("\nAtualizando CPFs na tabela adocoes...")
    cursor.execute("SELECT id, cpf_adotante FROM adocoes WHERE cpf_adotante IS NOT NULL AND cpf_adotante != ''")
    adocoes = cursor.fetchall()
    
    atualizados_adocao = 0
    for id_adocao, cpf in adocoes:
        cpf_formatado = formatar_cpf(cpf)
        cpf_limpo = ''.join(filter(str.isdigit, str(cpf)))
        if len(cpf_limpo) == 11 and cpf != cpf_formatado:
            cursor.execute("UPDATE adocoes SET cpf_adotante = ? WHERE id = ?", (cpf_formatado, id_adocao))
            atualizados_adocao += 1
            print(f"  Atualizado: Adoção {id_adocao} - {cpf} -> {cpf_formatado}")
    
    print(f"Total de CPFs de adotantes atualizados: {atualizados_adocao}")
    
    conn.commit()
    conn.close()
    
    print(f"\n=== Resumo ===")
    print(f"CPFs de animais atualizados: {atualizados}")
    print(f"CPFs de adotantes atualizados: {atualizados_adocao}")
    print(f"Total geral: {atualizados + atualizados_adocao}")

if __name__ == "__main__":
    main()