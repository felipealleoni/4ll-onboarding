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

## ensinar-robo

Monta com você a configuração do robô de atendimento do CRM, numa conversa: produtos e serviços com preço, o que o robô pode falar de valor, horário, perguntas comuns, jeito de falar, limites e respostas para objeções. No fim, você aprova um resumo e recebe um arquivo pronto para a 4ll aplicar no CRM.

**Como usar:** precisa do Claude Code no seu computador. Peça à 4ll o comando para colar.

**O que ela faz no seu computador**
- Cria uma pasta com a configuração. Não altera os arquivos que já são seus.
- Se você quiser, aprende com conversas exportadas do WhatsApp. Um programa esconde nomes, telefones, e-mails, documentos e endereços antes de o Claude ler, e tenta separar as conversas que falam de saúde. Ele não é perfeito: um nome no meio de uma frase pode escapar. A lista das conversas que ficaram de fora fica na sua pasta, só para você.
- Os programas não usam a internet.
- Se faltar Python, pede a sua autorização antes de instalar.
- Não liga o robô e não envia mensagem a ninguém.

Empresas de saúde não usam a parte das conversas.
