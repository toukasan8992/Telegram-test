# Carteira Telegram — protótipo de demonstração

## O que este projeto faz
- Cria um identificador aleatório por sessão do navegador (não é ainda o ID autenticado do Telegram).
- Mantém saldo e histórico separados por sessão em SQLite.
- Permite simular depósito com taxa fixa fictícia de R$ 5,00.
- Registra solicitação fictícia de saque a partir de R$ 25,00, com taxa calculada de 20%.
- Não envia nem recebe Pix real.

## Testar localmente
```bash
pip install -r requirements.txt
python app.py
```
Abra `http://127.0.0.1:5000`.

## Publicar no Render
1. Crie um repositório GitHub e envie todos os arquivos mantendo a estrutura.
2. No Render, escolha **New > Web Service** e conecte o repositório.
3. Build Command: `pip install -r requirements.txt`
4. Start Command: `gunicorn app:app`
5. Environment Variables:
   - `DEMO_MODE=true`
   - `FLASK_SECRET_KEY`: crie uma chave longa e aleatória.
6. Deploy.

**Atenção ao armazenamento:** o SQLite no disco efêmero do Render pode ser apagado em novo deploy/reinício. Para testes persistentes, configure um disco persistente e `DATABASE_PATH`, ou migre para PostgreSQL.

## Sobre Woovi
O protótipo ainda não chama a Woovi. Para a integração real, primeiro será necessário:
- Abrir/validar a conta empresarial e confirmar com a Woovi se o modelo de carteira/saldo de usuários e pagamentos a terceiros é permitido.
- Usar as credenciais e URLs oficiais do sandbox.
- Criar cobrança no backend, guardar `correlationID` e creditar somente após webhook autêntico `OPENPIX:CHARGE_COMPLETED`, validando valor, status e identificador.
- Implementar proteção contra webhook repetido (idempotência).
- Implementar saque somente com produto/API habilitado e processo de validação de titularidade/risco.
- Autenticar o Telegram Mini App validando `initData` no servidor. Não confiar em ID enviado pelo JavaScript.

Não mude `DEMO_MODE` para `false` esperando pagamentos reais: este projeto não contém a integração de produção nem autenticação Telegram.
