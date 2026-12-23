# O arquivo da configuração

O arquivo se chama `configuracao.json`. O dono não precisa ver este formato: ele aprova o resumo.

- Campo sem resposta fica de fora. O que falta vai para `pendentes`, em português.
- Campo que não está na tabela é recusado.
- Um emoji conta como 2 letras.
- Nomes e títulos iguais, mesmo com acento ou maiúscula diferente, contam como repetidos.
- Dinheiro só entra em `procedimentos.preco` e em `base_conhecimento.conteudo` (taxa de entrega, por exemplo). Nem no nome do item. O preço de um item nunca vai para a base.
- Marcas como `[nome]` e `[telefone]`, que vêm das conversas, nunca entram.

| Campo | O que é | Limite |
|---|---|---|
| `versao` | sempre `1`, obrigatório | |
| `robo.nome` | nome do robô, obrigatório quando há `robo`: grave o bloco `robo` depois que o nome for escolhido | 60 letras |
| `robo.tratamento` | `voce` ou `senhor` | |
| `robo.sobre_o_negocio` | o que a empresa faz e para quem | 2000 letras |
| `procedimentos` | lista de produtos e serviços | 300 itens |
| `procedimentos.nome` | obrigatório, sem repetir | 80 letras |
| `procedimentos.descricao` | o que é, sem preço | 300 letras |
| `procedimentos.preco` | número, como `350` ou `89.9`, sem ponto de milhar; sem preço, `null` | de 0.01 a 9999999.99 |
| `procedimentos.preco_tipo` | `fixo` ou `a_partir_de` | |
| `procedimentos.robo_informa_valor` | `true` só com um sim claro do dono e com preço | |
| `procedimentos.duracao_min` | minutos, número inteiro | de 5 a 480 |
| `procedimentos.retorno` | `{"qtd": 45, "unidade": "dias"}`, `dias` ou `meses`; ou `null` | de 1 a 999 |
| `procedimentos.ativo` | `false` para item parado | |
| `base_conhecimento` | perguntas comuns | 60 itens |
| `base_conhecimento.titulo` | obrigatório, sem repetir | 120 letras |
| `base_conhecimento.conteudo` | obrigatório, só fato confirmado pelo dono | 4000 letras |
| `base_conhecimento.tipo` | sempre `fato` | |
| `horario.fuso` | `America/Sao_Paulo` ou outro fuso do Brasil | |
| `horario.janelas` | `{"dia": 1, "inicio": "08:00", "fim": "18:00"}`; domingo é 0; uma por dia | |
| `horario.excecoes` | feriados e folgas, como `2026-12-25` | 60 itens |
| `profissionais.nome` | sem repetir | 80 letras |
| `profissionais.procedimentos` | nomes que estão na lista de itens | |
| `profissionais.ativo` | `false` para quem saiu | |
| `equipe.nome` | quem vai receber o convite | 120 letras |
| `equipe.email` | sem repetir | |
| `equipe.papel` | `membro` ou `vendedor`; dono, nunca | |
| `voz` | jeito de falar | 2000 letras somando tudo |
| `voz.tom` | `formal`, `proximo` ou `direto` | |
| `voz.tamanho` | `curta` ou `normal` | |
| `voz.emoji` | `nunca` ou `as_vezes` | |
| `voz.cumprimento` | a primeira frase | 200 letras |
| `voz.despedida` | a última frase | 200 letras |
| `voz.usa` | palavras da casa | 15 itens de 40 letras |
| `voz.evita` | palavras que não usa | 15 itens de 40 letras |
| `voz.exemplos` | respostas reais ou aprovadas pelo dono | 3 itens de 200 letras |
| `negocio` | limites e venda | 1500 letras somando tudo |
| `negocio.nunca_prometer` | o que o robô não pode prometer | 10 itens de 160 letras |
| `negocio.nao_atende` | o que a empresa não faz | 300 letras |
| `negocio.por_que` | por que escolhem a empresa | 300 letras |
| `negocio.urgencia` | o que fazer em urgência, com o telefone | 300 letras |
| `negocio.regras_profissao` | regras da profissão, ditas pelo dono | 500 letras |
| `negocio.ja_cliente` | situações de quem já é cliente | 6 itens |
| `negocio.ja_cliente.situacao` | obrigatório, como "Quer remarcar" | 60 letras |
| `negocio.ja_cliente.resposta` | obrigatório, o que o robô faz | 200 letras |
| `negocio.perguntas` | perguntas para entender o cliente | 5 itens de 160 letras |
| `negocio.proximo_passo` | para onde a conversa vai | 160 letras |
| `negocio.revisar_em` | data para rever tudo | |
| `objecoes` | fichas de objeção | 20 itens |
| `objecoes.tipo` | obrigatório: `preco`, `vou_pensar`, `falar_com_alguem`, `horario`, `concorrente`, `confianca`, `medo` ou `outra` | |
| `objecoes.nome` | obrigatório, sem repetir | 60 letras |
| `objecoes.frases` | como o cliente fala | 6 itens de 120 letras |
| `objecoes.pergunta` | a pergunta que descobre o motivo | 160 letras |
| `objecoes.resposta` | aprovada pelo dono; sem ela, a ficha fica guardada e o robô não usa | 400 letras |
| `objecoes.nao_dizer` | o que evitar, começando com "Não" | 200 letras |
| `objecoes.proximo_passo` | o convite que vem depois | 160 letras |
| `objecoes.chamar_pessoa` | quando passar para alguém da equipe | 160 letras |
| `pendentes` | o que falta decidir, em português | |

## Exemplo curto

```json
{
  "versao": 1,
  "robo": { "nome": "Bia", "tratamento": "voce", "sobre_o_negocio": "Salão de bairro, com hora marcada." },
  "procedimentos": [
    { "nome": "Coloração", "preco": 350, "preco_tipo": "a_partir_de", "robo_informa_valor": true, "duracao_min": 120 },
    { "nome": "Penteado para festa", "preco": null }
  ],
  "pendentes": ["Quanto tempo dura o penteado para festa"]
}
```
