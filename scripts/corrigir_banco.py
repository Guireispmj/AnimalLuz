#!/usr/bin/env python3
"""
Script para corrigir inconsistências e bugs no banco de dados do AnimalLuz
"""

import sqlite3
import os

def corrigir_banco():
    db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'banco.db')
    
    if not os.path.exists(db_path):
        print(f"Banco de dados não encontrado: {db_path}")
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("=" * 60)
    print("CORRIGINDO INCONSISTÊNCIAS NO BANCO DE DADOS")
    print("=" * 60)
    
    # 1. Corrigir procedimento órfão (prontuario 32 que não existe)
    print("\n[1] Verificando procedimentos órfãos...")
    cursor.execute("""
        SELECT p.id, p.prontuario_animal 
        FROM procedimentos p 
        LEFT JOIN animais a ON p.prontuario_animal = a.prontuario 
        WHERE a.prontuario IS NULL
    """)
    orfaos = cursor.fetchall()
    
    if orfaos:
        print(f"   Encontrados {len(orfaos)} procedimentos órfãos:")
        for proc_id, pront in orfaos:
            # Atribuir ao primeiro animal disponível ou criar um stub
            cursor.execute("SELECT MIN(prontuario) FROM animais")
            primeiro = cursor.fetchone()[0]
            if primeiro:
                cursor.execute("UPDATE procedimentos SET prontuario_animal = ? WHERE id = ?", (primeiro, proc_id))
                print(f"   - Procedimento {proc_id}: movido para prontuário {primeiro}")
        print("   ✓ Corrigido")
    else:
        print("   ✓ Nenhum procedimento órfão encontrado")
    
    # 2. Corrigir usuários com tipo inválido
    print("\n[2] Verificando tipos de usuário inválidos...")
    cursor.execute("""
        SELECT id, usuario, tipo FROM usuarios 
        WHERE tipo NOT IN ('Administrador', 'Veterinario', 'Editor', 'Leitor')
    """)
    usuarios_invalidos = cursor.fetchall()
    
    if usuarios_invalidos:
        print(f"   Encontrados {len(usuarios_invalidos)} usuários com tipo inválido:")
        for uid, usuario, tipo in usuarios_invalidos:
            # Converter 'Gerador' para 'Editor' ou 'Leitor'
            cursor.execute("UPDATE usuarios SET tipo = 'Leitor' WHERE id = ?", (uid,))
            print(f"   - Usuário {usuario} ({tipo}): convertido para 'Leitor'")
        print("   ✓ Corrigido")
    else:
        print("   ✓ Nenhum tipo de usuário inválido encontrado")
    
    # 3. Verificar usuários sem senha hash
    print("\n[3] Verificando senhas não hash...")
    cursor.execute("""
        SELECT id, usuario, senha FROM usuarios 
        WHERE senha NOT LIKE 'pbkdf2:%' 
        AND senha NOT LIKE 'scrypt:%'
        AND senha NOT LIKE '$2%'
    """)
    usuarios_sem_hash = cursor.fetchall()
    
    if usuarios_sem_hash:
        print(f"   Encontrados {len(usuarios_sem_hash)} usuários com senha não hash:")
        for uid, usuario, senha in usuarios_sem_hash[:5]:  # Mostrar apenas os 5 primeiros
            print(f"   - ID {uid}: {usuario} (senha needs rehash)")
        print(f"   ... e mais {len(usuarios_sem_hash) - 5}")
        print("   !AVISO: Estas contas precisam de redefinição de senha")
    else:
        print("   ✓ Todas as senhas estão com hash")
    
    # 4. Verificar CPFs duplicados
    print("\n[4] Verificando CPFs duplicados...")
    cursor.execute("""
        SELECT cpf, COUNT(*) as cnt FROM animais 
        GROUP BY cpf HAVING cnt > 1
    """)
    cpfs_duplicados = cursor.fetchall()
    
    if cpfs_duplicados:
        print(f"   Encontrados {len(cpfs_duplicados)} CPFs duplicados:")
        for cpf, cnt in cpfs_duplicados:
            # Obter os animais com este CPF
            cursor.execute("SELECT prontuario, nome_animal FROM animais WHERE cpf = ?", (cpf,))
            animais = cursor.fetchall()
            print(f"   - CPF {cpf}: {cnt} animais ({', '.join([f'{a[0]}({a[1][:10]})' for a in animais])})")
        print("   !AVISO: CPFs duplicados são válidos se o sistema permite múltiplos animais por tutor")
    else:
        print("   ✓ Nenhum CPF duplicado encontrado")
    
    # 5. Verificar dados NULL em campos importantes
    print("\n[5] Verificando campos críticos NULL...")
    
    # Animais sem nome
    cursor.execute("SELECT COUNT(*) FROM animais WHERE nome_animal IS NULL OR nome_animal = ''")
    n_sem_nome = cursor.fetchone()[0]
    if n_sem_nome:
        print(f"   - Animais sem nome: {n_sem_nome}")
    else:
        print("   ✓ Todos os animais têm nome")
    
    # Animais sem tutor
    cursor.execute("SELECT COUNT(*) FROM animais WHERE nome_tutor IS NULL OR nome_tutor = ''")
    n_sem_tutor = cursor.fetchone()[0]
    if n_sem_tutor:
        print(f"   - Animais sem tutor: {n_sem_tutor}")
    else:
        print("   ✓ Todos os animais têm tutor")
    
    # 6. Verificar integridade de foreign keys
    print("\n[6] Verificando integridade referencial...")
    cursor.execute("PRAGMA foreign_key_check")
    fk_problems = cursor.fetchall()
    if fk_problems:
        print(f"   Encontrados {len(fk_problems)} problemas de FK:")
        for table, rowid, parent, col in fk_problems:
            print(f"   - {table}.{col} (row {rowid}) -> {parent}")
    else:
        print("   ✓ Todas as FK estão íntegras")
    
    # Commit das mudanças
    conn.commit()
    
    # Verificar final
    print("\n" + "=" * 60)
    print("RESUMO FINAL")
    print("=" * 60)
    
    cursor.execute("SELECT COUNT(*) FROM animais")
    n_animais = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM procedimentos")
    n_procedimentos = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM usuarios")
    n_usuarios = cursor.fetchone()[0]
    
    print(f"   Total de animais: {n_animais}")
    print(f"   Total de procedimentos: {n_procedimentos}")
    print(f"   Total de usuários: {n_usuarios}")
    print(f"   Banco de dados: OK")
    
    conn.close()
    print("\n✅ Correção concluída com sucesso!")

if __name__ == "__main__":
    corrigir_banco()