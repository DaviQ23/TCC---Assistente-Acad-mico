"""Crie ou troque a senha local do grupo; ela não aparece no terminal."""
from getpass import getpass
from backend.auth import configure, credentials

if __name__ == '__main__':
    print('Configuração da senha dos administradores do Assistente Acadêmico Local.')
    if credentials():
        if input('Já existe uma senha. Substituir e revogar as sessões existentes? [s/N] ').lower() != 's':
            raise SystemExit('Nenhuma alteração realizada.')
    password=getpass('Nova senha (mínimo 12 caracteres): ')
    if password != getpass('Repita a senha: '):
        raise SystemExit('As senhas não coincidem. Nenhuma alteração realizada.')
    try: configure(password)
    except ValueError as exc: raise SystemExit(str(exc))
    print('Senha configurada. Abra a opção Administração no site e entre com essa senha.')
