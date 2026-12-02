#!/usr/bin/env python3
"""
Script de Manutenção Preventiva do Sistema AnimalLuz
Executar periodicamente para manter a integridade do sistema
"""

import sqlite3
import os
import shutil
from datetime import datetime, timedelta
import hashlib
import secrets

def main():
    db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'banco.db')
    
    if not os.path.exists(db_path):
        print("Banco de dados não encontrado!")
        return
    
    print("=" * 60)
    print("MANUTENÇÃO PREVENTIVA DO SISTEMA ANIMALLUZ")
    print("=" * 60)
    print(f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 1. Limpar eventos antigos da agenda
    print("[1] Limpando eventos antigos da agenda...")
    hoje = datetime.now().date()
    cursor.execute("DELETE FROM agenda_eventos WHERE data_evento < ?", (hoje,))
    eventos_deletados = cursor.rowcount
    print(f"   ✓ {eventos_deletados} eventos antigos removidos")
    
    # 2. Limpar anexos órfãos
    print("\n[2] Verificando anexos...")
    cursor.execute("""
        SELECT a.id, a.filepath 
        FROM attachments a 
        LEFT JOIN procedimentos p ON a.procedimento_id = p.id 
        WHERE p.id IS NULL
        AND a.animal_id IS NULL
    """)
    anexos_orfaos = cursor.fetchall()
    if anexos_orfaos:
        print(f"   ⚠️ {len(anexos_orfaos)} anexos órfãos encontrados")
        print("   (Mantenha para referência)")
    else:
        print("   ✓ Nenhum anexo órfão")
    
    # 3. Verificar integridade do banco
    print("\n[3] Verificando integridade do banco...")
    cursor.execute("PRAGMA integrity_check")
    resultado = cursor.fetchone()
    if resultado[0] == 'ok':
        print("   ✓ Banco de dados íntegro")
    else:
        print(f"   ⚠️ Problemas encontrados: {resultado}")
    
    # 4. Verificar CPFs válidos
    print("\n[4] Verificando formato de CPFs...")
    cursor.execute("SELECT COUNT(*) FROM animais WHERE cpf IS NULL OR cpf = ''")
    cpf_nulos = cursor.fetchone()[0]
    if cpf_nulos:
        print(f"   ⚠️ {cpf_nulos} animais sem CPF")
    else:
        print("   ✓ Todos os animais têm CPF")
    
    # 5. Verificar usuários ativos
    print("\n[5] Verificando usuários...")
    cursor.execute("SELECT COUNT(*) FROM usuarios WHERE tipo IN ('Administrador', 'Veterinario', 'Editor', 'Leitor')")
    usuarios_validos = cursor.fetchone()[0]
    print(f"   ✓ {usuarios_validos} usuários com tipos válidos")
    
    # 6. Verificar espécies ativas
    print("\n[6] Verificando espécies...")
    cursor.execute("SELECT COUNT(*) FROM species WHERE ativo = 1")
    especies_ativas = cursor.fetchone()[0]
    print(f"   ✓ {especies_ativas} espécies ativas")
    
    # 7.Backup automático (se solicitado)
    print("\n[7] Verificando necessidade de backup...")
    backups_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'backups')
    if os.path.exists(backups_dir):
        backups = [f for f in os.listdir(backups_dir) if f.endswith('.db')]
        if backups:
            ultimo_backup = max([os.path.getmtime(os.path.join(backups_dir, f)) for f in backups])
            dias_desde_backup = (datetime.now() - datetime.fromtimestamp(ultimo_backup)).days
            if dias_desde_backup > 7:
                print(f"   ⚠️ Último backup há {dias_desde_backup} dias - considere fazer um backup")
            else:
                print(f"   ✓ Último backup há {dias_desde_backup} dias")
    
    # Commit
    conn.commit()
    
    # Estatísticas finais
    print("\n" + "=" * 60)
    print("ESTATÍSTICAS DO SISTEMA")
    print("=" * 60)
    
    cursor.execute("SELECT COUNT(*) FROM animais")
    n_animais = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM procedimentos")
    n_procedimentos = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM usuarios")
    n_usuarios = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM agenda_eventos")
    n_eventos = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM estoque_itens")
    n_itens = cursor.fetchone()[0]
    
    print(f"   Animais cadastrados: {n_animais}")
    print(f"   Procedimentos: {n_procedimentos}")
    print(f"   Usuários: {n_usuarios}")
    print(f"   Eventos na agenda: {n_eventos}")
    print(f"   Itens em estoque: {n_itens}")
    
    conn.close()
    
    print("\n✅ Manutenção preventiva concluída!")
    print("\nDICA: Execute este script semanalmente para manter o sistema saudável")

if __name__ == "__main__":
    main()