#!/usr/bin/env python3
"""Confere o arquivo com a configuração do robô e escreve o resumo para o dono.

  python configuracao.py conferir ARQUIVO    lista o que precisa de ajuste e o que falta do essencial
  python configuracao.py resumo ARQUIVO      mostra tudo em português, para o dono aprovar

Só lê o arquivo. Não usa internet. Quem decide o que entra no CRM é o servidor; aqui é uma ajuda.
"""
import json, re, sys, unicodedata
from datetime import date
from pathlib import Path

# Máximo de letras de cada texto e de itens de cada lista. A tabela de referencias/formato.md repete estes números.
LIMITES = {
    'robo.nome': 60, 'robo.sobre_o_negocio': 2000,
    'procedimentos': 300, 'procedimentos.nome': 80, 'procedimentos.descricao': 300,
    'base_conhecimento': 60, 'base_conhecimento.titulo': 120, 'base_conhecimento.conteudo': 4000,
    'horario.excecoes': 60,
    'profissionais.nome': 80,
    'equipe.nome': 120,
    'voz': 2000, 'voz.cumprimento': 200, 'voz.despedida': 200, 'voz.usa': 15, 'voz.usa.texto': 40, 'voz.evita': 15, 'voz.evita.texto': 40,
    'voz.exemplos': 3, 'voz.exemplos.texto': 200,
    'negocio': 1500, 'negocio.nunca_prometer': 10, 'negocio.nunca_prometer.texto': 160, 'negocio.nao_atende': 300, 'negocio.por_que': 300,
    'negocio.urgencia': 300, 'negocio.regras_profissao': 500, 'negocio.ja_cliente': 6, 'negocio.ja_cliente.situacao': 60, 'negocio.ja_cliente.resposta': 200,
    'negocio.perguntas': 5, 'negocio.perguntas.texto': 160, 'negocio.proximo_passo': 160,
    'objecoes': 20, 'objecoes.nome': 60, 'objecoes.frases': 6, 'objecoes.frases.texto': 120, 'objecoes.pergunta': 160, 'objecoes.resposta': 400,
    'objecoes.nao_dizer': 200, 'objecoes.proximo_passo': 160, 'objecoes.chamar_pessoa': 160,
}
PRECO_MAX = 9_999_999.99
FUSOS = ['America/' + c for c in ('Araguaina Bahia Belem Boa_Vista Campo_Grande Cuiaba Eirunepe Fortaleza Maceio Manaus Noronha '
                                  'Porto_Velho Recife Rio_Branco Santarem Sao_Paulo').split()]
CIDADES = {'Araguaina': 'Araguaína', 'Belem': 'Belém', 'Cuiaba': 'Cuiabá', 'Eirunepe': 'Eirunepé', 'Maceio': 'Maceió', 'Santarem': 'Santarém', 'Sao_Paulo': 'São Paulo'}
TIPOS = ('preco', 'vou_pensar', 'falar_com_alguem', 'horario', 'concorrente', 'confianca', 'medo', 'outra')
TONS = {'formal': 'formal', 'proximo': 'próximo', 'direto': 'direto'}
TAMANHOS = {'curta': 'mensagens curtas', 'normal': 'mensagens um pouco mais explicadas'}
EMOJIS = {'nunca': 'sem emoji', 'as_vezes': 'emoji às vezes'}
PAPEIS = {'membro': 'Membro', 'vendedor': 'Vendedor'}
DIAS = ['Domingo', 'Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado']

NUMERO = r'(?:(?<![\d.,])\d[\d.,]*|dois|duas|tr[eê]s|quatro|cinco|seis|sete|oito|nove|dez|quinze|vinte|trinta|quarenta|cinquenta|sessenta|setenta|oitenta|noventa|cem|cento|duzentos|trezentos|quatrocentos|quinhentos|mil)'
VALOR = r'(?<![\d.,])\d[\d.,]{0,12}'
UNIDADE = r'(?:%|por cento|x\b|vez|min|hs?\b|hor|dia|seman|m[eê]s|ano|sess|pessoa|ite[mn]|pe[çc]a|mm?\b|cm|km|metro|kg|g\b|ml|quadra)'
DEPOIS_DO_VALOR = r'(?=\s*(?:$|[;!?)]|,(?!\s*\d)|(?:no (?:pix|dinheiro|cart[aã]o)|[àa] vista|cada|o|com|mais)\b|por (?!cento)))'
DINHEIRO = re.compile('|'.join((
    r'\b(?:R|US)?\$',
    rf'\b(?:{NUMERO}|um)\s*(?:mil\s+)?(?:reais|contos?|pilas?)\b',
    rf'\b(?!1\s){NUMERO}\s*(?:mil\s+)?real\b',
    r'\b(?:1|um)\s+real\b(?=\s*(?:$|[.,;:!?)]|(?:de|a|por|em|no|na|cada|mais|e)\b))',  # "um real diferencial" não é valor
    r'(?<![\d,.])\d[\d.]*,\d\d(?!\d|\s*(?:%|(?:mm?|cm|km|kg|g|ml|l|m2|m²)\b))',
    # Valor sem a palavra "reais": "custa 150", "sai por 90", "a partir de 350", "3x de 90", "150 no pix".
    rf'\b(?:cust(?:a|am|ou|ava)|cobr(?:o|a|am|amos)|pre[çc]o|valor)(?::\s*|\s+)(?:(?:é|de|por|em|uns|umas|só|apenas|cerca|a|partir|torno)\s+){{0,4}}{VALOR}(?!\d|\s*{UNIDADE})',
    rf'\b(?:sai|saem|fica|ficam|por)\s+(?:(?:por|uns|umas|só|apenas)\s+){{0,2}}(?=\d\d){VALOR}(?!\d){DEPOIS_DO_VALOR}',
    rf'\ba partir de\s+(?!(?:19|20)\d\d\b)(?=\d{{3}}|\d\.\d){VALOR}(?!\d){DEPOIS_DO_VALOR}',
    rf'\b\d{{1,2}}\s*(?:x|vezes)\s+(?:iguais\s+)?de\s+{VALOR}(?!\d|\s*{UNIDADE})',
    rf'(?=(?<![\d.,])\d\d){VALOR}(?!\d)\s*(?:no (?:pix|dinheiro)|[àa] vista)\b',
)), re.I)
ESCONDIDO = re.compile(r'\[(?:nome|telefone|e-mail|link|perfil|chave|cnpj|cpf|documento|cartão|cep|endereço|número|data)\]', re.I)
EMAIL = re.compile(r'[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+')
HORA = re.compile(r'(?:[01]\d|2[0-3]):[0-5]\d')
ESCOLHAS = ('tom', 'tamanho', 'emoji', 'revisar_em')  # não são texto livre: ficam fora da soma


class Erro(Exception):
    pass


class ComPonto(float):
    """Número escrito com ponto de milhar, como 1.200, que o arquivo leria como 1,20."""


def igual(nome):
    return ' '.join(unicodedata.normalize('NFD', nome).encode('ascii', 'ignore').decode().lower().split()) or nome.strip()


def tamanho(texto):
    """Conta como o CRM conta: um emoji vale 2."""
    return len(texto.encode('utf-16-le', 'surrogatepass')) // 2


def ler_data(valor):
    if isinstance(valor, str):
        m = re.fullmatch(r'(\d{4})-(\d{1,2})-(\d{1,2})', valor.strip()) or re.fullmatch(r'(\d{1,2})/(\d{1,2})/(\d{4})', valor.strip())
        if m:
            a, b, c = map(int, m.groups())
            try:
                return date(a, b, c) if a > 31 else date(c, b, a)
            except ValueError:
                pass
    return None


# ---------- regras: cada uma recebe (valor, campo, erros) e anota o que achar

def texto(limite=None, dinheiro=True):
    def regra(v, campo, erros):
        if not isinstance(v, str) or not v.strip():
            erros.append((campo, 'precisa ser um texto, e não pode ficar vazio'))
        elif limite and tamanho(v.strip()) > LIMITES[limite]:
            erros.append((campo, f'tem {tamanho(v.strip())} letras; o máximo é {LIMITES[limite]}'))
        elif ESCONDIDO.search(v):
            erros.append((campo, 'tem a marca de um dado escondido, como [nome]: escreva a frase sem ela'))
        elif not dinheiro and DINHEIRO.search(v):
            erros.append((campo, 'tem valor em dinheiro. O preço sai da lista de itens'))
    return regra


def opcao(*opcoes):
    def regra(v, campo, erros):
        if not isinstance(v, str) or v not in opcoes:
            erros.append((campo, 'precisa ser um destes: ' + ', '.join(opcoes)))
    return regra


def inteiro(menor, maior):
    def regra(v, campo, erros):
        if type(v) is not int or not menor <= v <= maior:
            erros.append((campo, f'precisa ser um número inteiro de {menor} a {maior}'))
    return regra


def sim_ou_nao(v, campo, erros):
    if type(v) is not bool:
        erros.append((campo, 'precisa ser verdadeiro ou falso'))


def preco(v, campo, erros):
    if isinstance(v, ComPonto):
        erros.append((campo, f'tem ponto de milhar: escreva {v * 1000:.0f}, sem o ponto'))
    elif type(v) not in (int, float) or not 0.01 <= v <= PRECO_MAX or round(v, 2) != v:
        erros.append((campo, 'precisa ser um número maior que zero, com até 2 casas, como 1200 ou 89.9'))


def data(v, campo, erros):
    if not ler_data(v):
        erros.append((campo, 'precisa ser uma data que existe, como 2026-12-25'))


def hora(v, campo, erros):
    if not isinstance(v, str) or not HORA.fullmatch(v):
        erros.append((campo, 'precisa ser uma hora de 00:00 a 23:59'))


def email(v, campo, erros):
    if not isinstance(v, str) or not EMAIL.fullmatch(v.strip()):
        erros.append((campo, 'precisa ser um e-mail válido'))


def ou_vazio(regra):
    return lambda v, campo, erros: None if v is None else regra(v, campo, erros)


def lista(item, limite=None, minimo=0, unico=None):
    """unico: o campo que não pode repetir de um item para o outro."""
    def regra(v, campo, erros):
        if not isinstance(v, list):
            erros.append((campo, 'precisa ser uma lista'))
        elif limite and len(v) > LIMITES[limite]:
            erros.append((campo, f'tem {len(v)}; o máximo é {LIMITES[limite]}'))
        elif len(v) < minimo:
            erros.append((campo, f'precisa ter pelo menos {minimo}'))
        else:
            vistos = set()
            for i, x in enumerate(v):
                item(x, f'{campo}[{i}]', erros)
                chave = x.get(unico) if unico and isinstance(x, dict) else None
                chave = igual(chave) if isinstance(chave, str) else chave if type(chave) is int else None
                if chave is not None and chave in vistos:
                    erros.append((f'{campo}[{i}].{unico}', 'está repetido'))
                vistos.add(chave)
    return regra


def objeto(campos, obrigatorios=(), soma=None):
    def regra(v, campo, erros):
        if not isinstance(v, dict):
            erros.append((campo or '(raiz)', 'está no formato errado'))
            return
        antes, prefixo = len(erros), campo + '.' if campo else ''
        for k in obrigatorios:
            if k not in v:
                erros.append((prefixo + k, 'falta preencher'))
        for k, x in v.items():
            if k in campos:
                campos[k](x, prefixo + k, erros)
            else:
                erros.append((prefixo + k, 'campo que não existe'))
        if soma and len(erros) == antes:
            total = sum(tamanho(t) for k, x in v.items() if k not in ESCOLHAS for t in textos_de(x))
            if total > LIMITES[soma]:
                erros.append((campo, f'os textos somam {total} letras; o máximo é {LIMITES[soma]}'))
    return regra


def textos_de(v):
    if isinstance(v, str):
        return [v.strip()]
    return [t for x in (v.values() if isinstance(v, dict) else v if isinstance(v, list) else []) for t in textos_de(x)]


def sem_valor(limite):
    return texto(limite, dinheiro=False)


ARQUIVO = objeto({
    'versao': lambda v, campo, erros: None if type(v) is int and v == 1 else erros.append((campo, 'precisa ser 1')),
    'robo': objeto({'nome': texto('robo.nome'), 'tratamento': opcao('voce', 'senhor'), 'sobre_o_negocio': sem_valor('robo.sobre_o_negocio')}, ['nome']),
    'procedimentos': lista(objeto({
        'nome': sem_valor('procedimentos.nome'), 'descricao': sem_valor('procedimentos.descricao'), 'preco': ou_vazio(preco), 'preco_tipo': opcao('fixo', 'a_partir_de'),
        'robo_informa_valor': sim_ou_nao, 'duracao_min': inteiro(5, 480), 'ativo': sim_ou_nao,
        'retorno': ou_vazio(objeto({'qtd': inteiro(1, 999), 'unidade': opcao('dias', 'meses')}, ['qtd', 'unidade'])),
    }, ['nome']), 'procedimentos', unico='nome'),
    'base_conhecimento': lista(objeto({'titulo': sem_valor('base_conhecimento.titulo'), 'conteudo': texto('base_conhecimento.conteudo'), 'tipo': opcao('fato')},
                                      ['titulo', 'conteudo']), 'base_conhecimento', unico='titulo'),
    'horario': objeto({'fuso': opcao(*FUSOS), 'excecoes': lista(data, 'horario.excecoes'),
                       'janelas': lista(objeto({'dia': inteiro(0, 6), 'inicio': hora, 'fim': hora}, ['dia', 'inicio', 'fim']), unico='dia')}),
    'profissionais': lista(objeto({'nome': texto('profissionais.nome'), 'procedimentos': lista(texto()), 'ativo': sim_ou_nao}, ['nome']), unico='nome'),
    'equipe': lista(objeto({'nome': texto('equipe.nome'), 'email': email, 'papel': opcao('membro', 'vendedor')}, ['nome', 'email']), unico='email'),
    'voz': objeto({
        'tom': opcao(*TONS), 'tamanho': opcao(*TAMANHOS), 'emoji': opcao(*EMOJIS), 'cumprimento': sem_valor('voz.cumprimento'), 'despedida': sem_valor('voz.despedida'),
        'usa': lista(sem_valor('voz.usa.texto'), 'voz.usa'), 'evita': lista(sem_valor('voz.evita.texto'), 'voz.evita'),
        'exemplos': lista(sem_valor('voz.exemplos.texto'), 'voz.exemplos'),
    }, soma='voz'),
    'negocio': objeto({
        'nunca_prometer': lista(sem_valor('negocio.nunca_prometer.texto'), 'negocio.nunca_prometer'), 'nao_atende': sem_valor('negocio.nao_atende'),
        'por_que': sem_valor('negocio.por_que'), 'urgencia': sem_valor('negocio.urgencia'), 'regras_profissao': sem_valor('negocio.regras_profissao'),
        'ja_cliente': lista(objeto({'situacao': sem_valor('negocio.ja_cliente.situacao'), 'resposta': sem_valor('negocio.ja_cliente.resposta')},
                                   ['situacao', 'resposta']), 'negocio.ja_cliente'),
        'perguntas': lista(sem_valor('negocio.perguntas.texto'), 'negocio.perguntas'), 'proximo_passo': sem_valor('negocio.proximo_passo'), 'revisar_em': data,
    }, soma='negocio'),
    'objecoes': lista(objeto({
        'tipo': opcao(*TIPOS), 'nome': sem_valor('objecoes.nome'), 'frases': lista(sem_valor('objecoes.frases.texto'), 'objecoes.frases', minimo=1),
        'pergunta': sem_valor('objecoes.pergunta'), 'resposta': sem_valor('objecoes.resposta'), 'nao_dizer': sem_valor('objecoes.nao_dizer'),
        'proximo_passo': sem_valor('objecoes.proximo_passo'), 'chamar_pessoa': sem_valor('objecoes.chamar_pessoa'),
    }, ['tipo', 'nome']), 'objecoes', unico='nome'),
    'pendentes': lista(texto()),
}, ['versao'])


def validar(obj):
    """Lista de (campo, motivo). Vazia quando está tudo certo."""
    erros = []
    ARQUIVO(obj, '', erros)
    if not isinstance(obj, dict):
        return erros

    def itens(chave):
        v = obj.get(chave)
        return [(i, x) for i, x in enumerate(v) if isinstance(x, dict)] if isinstance(v, list) else []

    nomes = set()
    for i, p in itens('procedimentos'):
        if isinstance(p.get('nome'), str):
            nomes.add(p['nome'].strip().lower())
        if p.get('robo_informa_valor') is True and p.get('preco') is None:
            erros.append((f'procedimentos[{i}].robo_informa_valor', 'só pode informar o valor de item com preço'))
    for i, p in itens('profissionais'):
        for j, n in enumerate(p['procedimentos'] if isinstance(p.get('procedimentos'), list) else []):
            if isinstance(n, str) and n.strip() and n.strip().lower() not in nomes:
                erros.append((f'profissionais[{i}].procedimentos[{j}]', 'não está na lista de itens: escreva o nome igual, com os acentos'))
    horario = obj.get('horario')
    janelas = horario.get('janelas') if isinstance(horario, dict) else None
    for i, j in enumerate(janelas if isinstance(janelas, list) else []):
        if isinstance(j, dict):
            horas = [j.get('inicio'), j.get('fim')]
            if all(isinstance(h, str) and HORA.fullmatch(h) for h in horas) and horas[0] >= horas[1]:
                erros.append((f'horario.janelas[{i}].fim', 'precisa ser depois do início'))
    return erros


def faltas(obj):
    """O que ainda não foi respondido do essencial. Não é erro: a pessoa pode entregar assim. Supõe um arquivo já conferido."""
    robo, voz, negocio, horario = (obj.get(k) or {} for k in ('robo', 'voz', 'negocio', 'horario'))
    titulos = ' '.join(igual(b['titulo']) for b in obj.get('base_conhecimento') or [])
    urgencia = negocio.get('urgencia')
    objecoes = obj.get('objecoes') or []
    return [frase for falta, frase in [
        (not (robo.get('nome') or '').strip(), 'o nome do robô'),
        (not obj.get('procedimentos') and 'produto' not in titulos, 'os produtos e serviços (na loja com Nuvemshop, a pergunta comum "Produtos e preços")'),
        (not horario.get('janelas'), 'o horário de atendimento'),
        (not titulos, 'as perguntas comuns'),
        (not all(voz.get(k) for k in ('tom', 'tamanho', 'emoji')), 'o jeito de falar: tom, tamanho das mensagens e emoji'),
        (not negocio.get('nunca_prometer'), 'o que o robô nunca pode prometer'),
        (not objecoes, 'as objeções que o robô vai ouvir'),
        *[(not o.get(k), f'{frase} a objeção "{o["nome"]}"') for o in objecoes for k, frase in (('frases', 'como o cliente fala'), ('resposta', 'a resposta para'))],
        (urgencia and not re.search(r'\d{3}', urgencia), 'o telefone que o robô passa em caso de urgência'),
        (urgencia and 'urgencia' not in titulos, 'a pergunta comum "Urgência", com a mesma orientação'),
    ] if falta]


# ---------- resumo

def reais(v):
    return 'R$ ' + f'{v:,.2f}'.translate(str.maketrans(',.', '.,'))


def duracao(minutos):
    horas, resto = divmod(minutos, 60)
    return ' e '.join(t for t in (f"{horas} hora{'s' if horas > 1 else ''}" if horas else '', f'{resto} minutos' if resto else '') if t)


def linha_do_item(p):
    if p.get('preco') is None:
        return f"{p['nome']}: sem preço. O robô não fala valor."
    antes = 'a partir de ' if p.get('preco_tipo') == 'a_partir_de' else ''
    return f"{p['nome']}: {antes}{reais(p['preco'])}. O robô {'informa' if p.get('robo_informa_valor') else 'não informa o valor'}."


def resumo(obj):
    """Tudo o que está no arquivo, em português. Supõe um arquivo já conferido."""
    s = []

    def parte(titulo, linhas):
        linhas = [l for l in linhas if l]
        if linhas:
            s.append('\n'.join([titulo] + ['  ' + l for l in linhas]))

    def campo(o, chave, rotulo):
        v = o.get(chave)
        return f"{rotulo}: {'; '.join(v) if isinstance(v, list) else v}" if v else ''

    r = obj.get('robo') or {}
    if r:
        parte('O ROBÔ', [campo(r, 'nome', 'Nome'), 'Trata o cliente por ' + ('senhor ou senhora' if r.get('tratamento') == 'senhor' else 'você'), campo(r, 'sobre_o_negocio', 'Sobre o negócio')])

    itens = []
    for p in obj.get('procedimentos') or []:
        itens.append(linha_do_item(p))
        extra = [p.get('descricao'), f"Dura {duracao(p['duracao_min'])}." if p.get('duracao_min') else '', 'Está desativado.' if p.get('ativo') is False else '']
        if p.get('retorno'):
            extra.append(f"Retorno em {p['retorno']['qtd']} {p['retorno']['unidade']}.")
        if any(extra):
            itens.append('  ' + ' '.join(e for e in extra if e))
    parte(f"PRODUTOS E SERVIÇOS ({len(obj.get('procedimentos') or [])})", itens)

    h = obj.get('horario') or {}
    dias = {j['dia']: f"{DIAS[j['dia']]}: das {j['inicio']} às {j['fim']}" for j in h.get('janelas') or []}
    semana = [1, 2, 3, 4, 5, 6, 0]
    fechado = [DIAS[d].lower() for d in semana if d not in dias]
    parte('HORÁRIO', ([dias[d] for d in semana if d in dias] + ([f"Fechado: {', '.join(fechado)}"] if fechado else []) if dias else [])
          + (['Feriados e folgas: ' + ', '.join(f'{ler_data(d):%d/%m/%Y}' for d in h['excecoes'])] if h.get('excecoes') else [])
          + ([f"Fuso: {CIDADES.get(h['fuso'][8:], h['fuso'][8:].replace('_', ' '))}"] if h.get('fuso') else []))
    parte('PERGUNTAS COMUNS', [f"{b['titulo']}: {b['conteudo']}" for b in obj.get('base_conhecimento') or []])

    v = obj.get('voz') or {}
    estilo = ', '.join(t for t in (f"tom {TONS[v['tom']]}" if v.get('tom') else '', TAMANHOS.get(v.get('tamanho'), ''), EMOJIS.get(v.get('emoji'), '')) if t)
    parte('JEITO DE FALAR', [estilo[:1].upper() + estilo[1:], campo(v, 'cumprimento', 'Cumprimento'), campo(v, 'despedida', 'Despedida'), campo(v, 'usa', 'Usa'),
                            campo(v, 'evita', 'Evita')] + [f'Exemplo: {e}' for e in v.get('exemplos') or []])

    n = obj.get('negocio') or {}
    parte('LIMITES E VENDA', [f'Nunca prometer: {t}' for t in n.get('nunca_prometer') or []] + [
        campo(n, 'nao_atende', 'O que não atende'), campo(n, 'regras_profissao', 'Regras da profissão'), campo(n, 'urgencia', 'Urgência'), campo(n, 'por_que', 'Por que escolhem a empresa')]
        + [f'Pergunta ao cliente: {t}' for t in n.get('perguntas') or []] + [campo(n, 'proximo_passo', 'Próximo passo')]
        + [f"Quem já é cliente. {c['situacao']}: {c['resposta']}" for c in n.get('ja_cliente') or []]
        + ([f"Revisar em {ler_data(n['revisar_em']):%d/%m/%Y}"] if n.get('revisar_em') else []))

    objecoes = []
    for o in obj.get('objecoes') or []:
        objecoes.append(o['nome'])
        objecoes += ['  ' + l for l in (campo(o, 'frases', 'O cliente diz'), campo(o, 'pergunta', 'O robô pergunta'),
                                        campo(o, 'resposta', 'O robô responde') or 'O robô responde: falta definir. Até lá, ele não usa esta ficha.', campo(o, 'nao_dizer', 'Cuidado'),
                                        campo(o, 'proximo_passo', 'Próximo passo'), campo(o, 'chamar_pessoa', 'Chama uma pessoa')) if l]
    parte('OBJEÇÕES', objecoes)
    parte('PROFISSIONAIS', [p['nome'] + (': ' + ', '.join(p['procedimentos']) if p.get('procedimentos') else '') + (' (desativado)' if p.get('ativo') is False else '')
                            for p in obj.get('profissionais') or []])
    parte('EQUIPE PARA CONVIDAR', [f"{p['nome']}, {p['email']}, {PAPEIS[p.get('papel', 'membro')]}" for p in obj.get('equipe') or []])
    parte('FALTA DEFINIR', obj.get('pendentes') or [])
    return '\n\n'.join(s) or 'Nada preenchido ainda.'


def ler(caminho):
    def decimal(escrito):
        return (ComPonto if re.fullmatch(r'\d{1,3}\.\d{3}', escrito) else float)(escrito)
    try:
        return json.loads(Path(caminho).read_bytes().decode('utf-8-sig'), parse_float=decimal)
    except OSError:
        raise Erro('não consegui abrir o arquivo') from None
    except (ValueError, RecursionError):
        raise Erro('o arquivo não está no formato certo: confira vírgulas, aspas e chaves') from None


def main(a):
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if len(a) != 2 or a[0] not in ('conferir', 'resumo'):
        print(__doc__.strip())
        return 1
    try:
        obj = ler(a[1])
    except Erro as e:
        print(f'ERRO: {e}')
        return 1
    erros = validar(obj)
    if erros:
        print(f'Precisa de ajuste ({len(erros)}):')
        for campo, motivo in erros:
            print(f'- {campo}: {motivo}')
        return 1
    if a[0] == 'resumo':
        print(resumo(obj))
        return 0
    falta = faltas(obj)
    print('\n- '.join([f'Nada errado. Ainda falta ({len(falta)}):'] + falta) if falta else 'Tudo certo.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
