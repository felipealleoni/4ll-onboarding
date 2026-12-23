# 4ll-onboarding

Ferramentas da 4ll digital que ajudam o cliente a colocar o CRM para funcionar com o Claude.

## preparar-planilha-crm

Pega a planilha de outro sistema (Excel ou CSV) e deixa no formato de importação do CRM. Separa quem já é cliente de quem ainda não comprou, organiza compras, valores e última visita, e mostra as linhas que precisam de correção.

**Como usar:** no CRM, abra a tela de importação, copie o comando e cole no Claude Code.

**Sem o Claude Code:** baixe o arquivo `preparar-planilha-crm.zip` na página de versões e adicione como skill na sua conta do Claude. Ou preencha um dos modelos da pasta [modelos](skills/preparar-planilha-crm/modelos).

**O que ela faz no seu computador**
- Lê a planilha que você indicar. O arquivo original não é alterado.
- Cria uma pasta nova com o resultado.
- Se faltar Python, pede a sua autorização antes de instalar.
- O conversor não usa a internet. O Claude recebe os nomes das colunas, exemplos com nome, telefone e e-mail mascarados, e o resumo com os totais.

Antes de usar, apague da planilha CPF, cartão, senha e dados de saúde.
