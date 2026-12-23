#!/usr/bin/env python3
"""Adapta a planilha de outro sistema ao modelo de importação do CRM.

  python preparar.py ver ARQUIVO [ARQUIVO...]        mostra abas, colunas e a sugestão de mapa (dados mascarados)
                                                     --com-nomes: a pessoa confirmou que a linha tem os nomes das colunas
  python preparar.py valores ARQUIVO ABA LINHA COLUNA  lista os valores de uma coluna de serviço ou situação
  python preparar.py preparar mapa.json PASTA_SAIDA  gera a planilha pronta, a de linhas para conferir e o resumo
  python preparar.py modelos PASTA_SAIDA             gera as planilhas modelo em branco

Nunca altera o arquivo original. Não usa internet. Lê .xlsx, .xlsm e .csv.
"""
import csv, io, json, re, sys, unicodedata, zipfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# campo: (título no modelo, tipo, nomes parecidos em outros sistemas)
CAMPOS = {
    'nome': ('Nome', 'texto', 'nome|cliente|paciente|nome completo|nome do cliente|nome do paciente|contato|aluno|razao social|nome cli|nome cliente'),
    'telefone': ('Telefone', 'telefone', 'telefone|celular|whatsapp|fone|tel|telefone 1|telefone celular|numero|contato telefone|phone'),
    'email': ('E-mail', 'texto', 'e-mail|email|e mail|correio eletronico'),
    'nascimento': ('Nascimento', 'nascimento', 'nascimento|data de nascimento|dt nasc|dt nascimento|data nasc|aniversario'),
    'empresa': ('Empresa', 'texto', 'empresa|nome fantasia'),
    'entrada': ('Data de entrada', 'data', 'data de entrada|cadastro|data de cadastro|data do cadastro|dt cadastro|cliente desde|criado em|data de criacao|data do contato|data do orcamento'),
    'data': ('Data', 'data', 'data|data do atendimento|data da venda|data da compra|data atendimento|data venda|dt venda|dt atendimento|data do pedido|data da consulta|dt atend|data atend|dt compra'),
    'servicos': ('Serviços', 'servicos', 'servicos|servico|procedimento|procedimentos|produto|produtos|item|itens|descricao do servico|servico realizado|tratamento|mais feito'),
    'profissional': ('Profissional', 'texto', 'profissional|atendente|medico|dentista|colaborador|executante|funcionario|prof'),
    'valor': ('Valor', 'valor', 'valor|valor pago|valor total|preco|total da venda|valor da venda|valor recebido|valor r|vlr|vl|vlr total'),
    'primeira_visita': ('Primeira visita', 'data', 'primeira visita|primeiro atendimento|primeira compra|data da primeira compra'),
    'ultima_visita': ('Última visita', 'data', 'ultima visita|ultimo atendimento|ultima compra|data da ultima compra|ultima consulta|dt ultima visita|ult visita|ult compra'),
    'visitas': ('Visitas', 'inteiro', 'visitas|numero de visitas|qtd visitas|quantidade de visitas|atendimentos|qtd atendimentos|compras|qtd compras|numero de compras|frequencia'),
    'total_gasto': ('Total gasto', 'valor', 'total gasto|valor gasto|total comprado|faturamento|total de compras|total acumulado|ltv'),
    'interesse': ('Interesse', 'servicos', 'interesse|servico de interesse|produto de interesse|orcamento de'),
    'valor_orcamento': ('Valor do orçamento', 'valor', 'valor do orcamento|valor orcado|valor da proposta'),
    'situacao': ('Situação', 'texto', 'situacao|status|etapa|fase'),
    'motivo': ('Motivo da perda', 'texto', 'motivo|motivo da perda|motivo de perda|por que nao fechou'),
    'responsavel': ('Responsável', 'texto', 'responsavel|vendedor|consultor|dono'),
    'origem': ('Origem', 'texto', 'origem|como conheceu|canal|fonte|midia|onde conheceu'),
    'etiquetas': ('Etiquetas', 'texto', 'etiquetas|etiqueta|tags|tag|grupo|categoria'),
    'observacao': ('Observação', 'texto', 'observacao|observacoes|obs|anotacao|anotacoes|notas'),
    'aceita_receber': ('Aceita receber', 'simnao', 'aceita receber|aceitou receber|aceitou_receber|aceita mensagens|aceita whatsapp|opt in|optin|lgpd'),
}
PESSOA = ['nome', 'telefone', 'email', 'nascimento']
FIM = ['origem', 'etiquetas', 'observacao', 'aceita_receber']
TIPOS = {
    'historico': ('Clientes antigos, com cada compra', PESSOA + ['data', 'servicos', 'profissional', 'valor', 'situacao'] + FIM),
    'resumo': ('Clientes antigos, só o resumo', PESSOA + ['primeira_visita', 'ultima_visita', 'visitas', 'total_gasto', 'servicos', 'profissional'] + FIM),
    'leads': ('Contatos que ainda não compraram', PESSOA + ['empresa', 'entrada', 'interesse', 'valor_orcamento', 'situacao', 'motivo', 'responsavel'] + FIM),
    'tudo': ('Está tudo junto no mesmo arquivo', PESSOA + ['empresa', 'entrada', 'data', 'servicos', 'profissional', 'valor', 'primeira_visita', 'ultima_visita', 'visitas', 'total_gasto', 'interesse', 'valor_orcamento', 'situacao', 'motivo', 'responsavel'] + FIM),
}
SENSIVEL = re.compile(r'\b(cpf|rg|cnh|passaporte|senha|cartao|cvv|conta bancaria|pix|cartoes|senhas|prontuarios?|diagnosticos?|doencas?|alergias?|alergic[oa]|medicamentos?|medicacao|remedios?|anamnese|cid|religiao|saude|cirurgias?|gestantes?|gravida|gravidez|patologias?|comorbidades?|laudos?|sintomas?|queixas?|historico (medico|clinico)|tipo sanguineo|deficiencia)\b')
PESSOAL = re.compile(r'\b(nome|cliente|clientes|paciente|aluno|contato|pessoa|responsavel|mae|pai|conjuge|endereco|rua|bairro|cep|documento|doc|telefone|fone|celular|email|nasc|nascimento|idade|obs|observacao|anotacao|quem)\b')
LIVRES = ('observacao', 'motivo')
LIMITES = {'nome': 120, 'telefone': 40, 'email': 200, 'profissional': 80}
FORMATOS = {'DMA': 'dia/mês/ano', 'MDA': 'mês/dia/ano', 'AMD': 'ano-mês-dia'}
HOJE = date.today()


class Erro(Exception):
    pass


def sem_acento(t):
    t = unicodedata.normalize('NFD', str(t)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', t).strip()


def texto(v):
    if v is None:
        return ''
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if isinstance(v, (datetime, date)):
        return v.strftime('%d/%m/%Y')
    return re.sub(r'\s+', ' ', str(v)).strip()


def vazia(l):
    return all(texto(c) == '' for c in l)


# ---------- leitura

def ler_csv(p):
    b = p.read_bytes()
    if b[:2] in (b'\xff\xfe', b'\xfe\xff'):
        t = b.decode('utf-16')
    else:
        try:
            t = b.decode('utf-8-sig')
        except UnicodeDecodeError:
            t = b.decode('cp1252', 'replace')
    amostra = [l for l in t.splitlines()[:20] if l.strip()]
    sep = max(';,\t|', key=lambda s: (sum(l.count(s) for l in amostra), s == ';')) if amostra else ';'
    return {'Planilha': [list(l) for l in csv.reader(io.StringIO(t, newline=''), delimiter=sep)]}


def abrir(arq):
    p = Path(arq)
    if not p.is_file():
        raise Erro(f'Não achei o arquivo: {arq}')
    ext = p.suffix.lower()
    if ext in ('.csv', '.txt', '.tsv'):
        return ler_csv(p)
    if ext in ('.xlsx', '.xlsm'):
        try:
            wb = load_workbook(p, data_only=True)
        except Exception:
            raise Erro(f'Não consegui abrir {p.name}. Ele pode ter senha ou estar corrompido. Abra no Excel e salve de novo como .xlsx, sem senha.')
        abas = {ws.title: [list(l) for l in ws.iter_rows(values_only=True)] for ws in wb.worksheets if ws.sheet_state == 'visible'}
        with zipfile.ZipFile(p) as z:
            formulas = any(re.search(rb'<f[ >]', z.read(n)) for n in z.namelist() if n.startswith('xl/worksheets/sheet'))
        if formulas:
            for ws in load_workbook(p).worksheets:
                for i, l in enumerate(ws.iter_rows()) if ws.title in abas else ():
                    if any(c.data_type == 'f' and abas[ws.title][i][k] is None for k, c in enumerate(l)):
                        raise Erro(f'{p.name} tem fórmulas sem o resultado gravado (aba {ws.title}, linha {i + 1}). Abra no Excel, salve de novo e tente outra vez.')
        return abas
    if ext == '.xls':
        raise Erro(f'{p.name} está no formato antigo do Excel (.xls). Abra e salve como .xlsx.')
    raise Erro(f'{p.name} não é uma planilha que eu leio. Exporte em Excel (.xlsx) ou CSV.')


def achar_cabecalho(linhas):
    """A linha, entre as 15 primeiras, com mais nomes conhecidos; no empate, a primeira com mais textos."""
    nomes = {n for c in CAMPOS.values() for n in c[2].split('|')}
    melhor, nota = 0, (-1, -1)
    for i, l in enumerate(linhas[:15]):
        t = [sem_acento(c) for c in l if isinstance(c, str) and c.strip()]
        n = (sum(x in nomes for x in t), len(t))
        if n > nota:
            melhor, nota = i, n
    return melhor


# ---------- valores

def partes_data(t):
    t = re.sub(r'[ T]+\d{1,2}[:h]\d{2}.*$', '', t.strip())
    g = re.fullmatch(r'(\d{1,4})[/.\-](\d{1,2})[/.\-](\d{1,4})', t)
    return [g[1], g[2], g[3]] if g else None


def ler_data(v, formato, nascimento=False):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    g = partes_data(texto(v))
    if not g:
        return None
    if len(g[0]) == 4:
        a, m, d = g
    elif formato == 'MDA':
        m, d, a = g
    elif formato == 'DMA':
        d, m, a = g
    else:
        return None
    if len(a) not in (2, 4):
        return None
    ano = int(a)
    if len(a) == 2:
        ano += 2000
        if ano > HOJE.year + (0 if nascimento else 1):
            ano -= 100
    try:
        r = date(ano, int(m), int(d))
    except ValueError:
        return None
    return r if r.year >= 1900 else None


def formato_das_datas(valores):
    dma = mda = amd = duvida = 0
    for v in valores:
        if isinstance(v, (datetime, date)):
            continue
        g = partes_data(texto(v))
        if not g:
            continue
        if len(g[0]) == 4:
            amd += 1
        elif int(g[0]) > 12:
            dma += 1
        elif int(g[1]) > 12:
            mda += 1
        else:
            duvida += 1
    if dma and mda:
        return 'MISTURADO'
    if dma:
        return 'DMA'
    if mda:
        return 'MDA'
    if duvida:
        return 'DUVIDA'
    return 'AMD' if amd else 'DMA'


def ler_valor(v):
    """Reais. Devolve float ou None. '1.940,00', 'R$ 90', 90.5, '1.940' (mil novecentos e quarenta)."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return round(float(v), 2)
    t = re.sub(r'R\$|\s', '', texto(v))
    if re.fullmatch(r'-?(\d+|[1-9]\d{0,2}(\.\d{3})+),\d{1,2}', t):
        t = t.replace('.', '').replace(',', '.')
    elif re.fullmatch(r'-?[1-9]\d{0,2}(\.\d{3})+', t):
        t = t.replace('.', '')
    elif not re.fullmatch(r'-?\d+(\.\d{1,2})?', t):
        return None
    return round(float(t), 2)


def ler_telefone(v, ddd=''):
    """(telefone, aviso). Brasil sai como (11) 91234-5678; de fora mantém o +."""
    t = texto(v)
    if not t:
        return '', None
    if re.fullmatch(r'\d(\.\d+)?[eE]\+\d+', t):
        return '', 'telefone cortado pelo Excel (aparece como 5,5E+12)'
    fora = t.startswith('+') and not t.startswith('+55')
    d = re.sub(r'\D', '', t)
    if fora:
        return ('+' + d, None) if 8 <= len(d) <= 15 else ('', 'telefone incompleto')
    if len(d) in (12, 13) and d.startswith('55'):
        d = d[2:]
    if len(d) in (11, 12) and d.startswith('0'):
        d = d[1:]
    if len(d) == 11 and d[2] == '9':
        return f'({d[:2]}) {d[2:7]}-{d[7:]}', None
    if len(d) == 10:
        return f'({d[:2]}) {d[2:6]}-{d[6:]}', None
    if len(d) in (8, 9):
        return ler_telefone(ddd + d) if re.fullmatch(r'[1-9]\d', ddd) else ('', 'telefone sem DDD')
    return '', 'telefone com quantidade errada de números'


def limpar(t):
    # Texto que o Excel leria como fórmula perde o sinal da frente.
    return re.sub(r'^[\s=@+\-]+', '', t).strip()


def mascarar(campo, v):
    t = texto(v)
    if not t:
        return ''
    if re.fullmatch(r'[^\s@;,]+@[^\s@;,]+', t):
        a, _, b = t.partition('@')
        return a[:1] + '***@' + b
    if '@' in t:
        return f'texto com {len(t)} letras'
    d = re.sub(r'\D', '', t)
    if campo == 'telefone' or (len(d) >= 8 and not partes_data(t) and ler_valor(v) is None) or re.fullmatch(r'\+?\d{8,}', t):
        return re.sub(r'\d(?=(?:\D*\d){2})', '#', t)
    if campo in ('nome', 'responsavel', 'profissional'):
        return ' '.join(p[:1] + '***' for p in t.split()[:3])
    if campo == 'nascimento':
        return re.sub(r'\d', '#', t)
    if campo in (None, 'observacao', 'motivo') and re.search(r'[^\W\d_]', t):
        return f'texto com {len(t)} letras'
    return t[:40]


# ---------- ver

def sugerir(cab):
    mapa, usados = {}, set()
    for exato in (True, False):
        for campo, (_, _, nomes) in CAMPOS.items():
            if campo in mapa:
                continue
            for i, c in enumerate(cab):
                n = sem_acento(c)
                if not n or i in usados or SENSIVEL.search(n):
                    continue
                lista = [sem_acento(x) for x in nomes.split('|')]
                if n in lista if exato else any(len(x) > 5 and (n.startswith(x + ' ') or n.endswith(' ' + x)) for x in lista):
                    mapa[campo] = i
                    usados.add(i)
                    break
    return mapa


def parece_dado(c):
    return '@' in c or bool(partes_data(c)) or len(re.sub(r'\D', '', c)) >= 8


def sem_nomes(cab):
    """A linha não parece ter nomes de coluna: pode ser a linha de uma pessoa, então o conteúdo não aparece."""
    return len(sugerir(cab)) < 2 or any(parece_dado(c) for c in cab)


def ver(arquivos, confirmado=False):
    out = []
    for arq in arquivos:
        for aba, linhas in abrir(arq).items():
            if not linhas or all(vazia(l) for l in linhas):
                continue
            h = achar_cabecalho(linhas)
            cab = [texto(c) for c in linhas[h]]
            corpo = [l for l in linhas[h + 1:] if not vazia(l)]
            mapa = sugerir(cab)
            esconde = not confirmado and sem_nomes(cab)
            de = {} if esconde else {i: c for c, i in mapa.items()}
            cols, datas = [], []
            for i, c in enumerate(cab):
                vals = [l[i] for l in corpo if i < len(l) and texto(l[i])]
                if not c and not vals:
                    continue
                campo = de.get(i)
                sens = bool(SENSIVEL.search(sem_acento(c)))
                if campo and CAMPOS[campo][1] in ('data', 'nascimento'):
                    datas += vals
                cols.append({'coluna': f'(coluna {get_column_letter(i + 1)}, nome escondido)' if c and (esconde or parece_dado(c)) else c or f'(sem nome, coluna {get_column_letter(i + 1)})', 'vira': campo, 'preenchidas': len(vals),
                             **({'sensivel': 'deixar de fora'} if sens else {} if esconde else {'exemplos': list(dict.fromkeys(mascarar(campo, v) for v in vals[:40]))[:3]})})
            f = formato_das_datas(datas)
            out.append({'arquivo': str(Path(arq)), 'aba': aba, 'linha_cabecalho': h + 1, 'linhas': len(corpo), 'formato_data': f,
                        **({'texto_livre': 'Há coluna de observação. Ela pode ter dado de saúde, CPF ou outra informação delicada escrita no meio do texto, e o conversor não percebe. Só ligue se a pessoa conferiu e quer trazer.'} if any(c in mapa for c in LIVRES) else {}),
                        'nomes_repetidos': sorted({c for c in cab if c and cab.count(c) > 1 and not esconde and not parece_dado(c)}),
                        **({'atencao': 'Não reconheci os nomes das colunas. Pergunte se a planilha tem uma linha com esses nomes. Tem: rode de novo com --com-nomes. Não tem: peça para a pessoa pôr uma linha no topo.'} if esconde else {}),
                        'colunas': cols, 'mapa_sugerido': {} if esconde else {c: cab[i] for c, i in mapa.items() if not parece_dado(cab[i])}})
    print(json.dumps(out, ensure_ascii=False, indent=1))


def valores(arq, aba, linha, coluna, confirmado=False):
    """Os valores de uma coluna de serviço ou situação. As outras, só com o ok da pessoa e só o que se repete."""
    abas = abrir(arq)
    if aba not in abas:
        raise Erro(f'A planilha não tem a aba "{aba}". Abas: ' + ', '.join(abas))
    linhas, h = abas[aba], int(linha) - 1
    cab = [texto(c) for c in linhas[h]] if 0 <= h < len(linhas) else []
    if cab.count(coluna) != 1:
        raise Erro('Não achei essa coluna, ou ela aparece mais de uma vez.')
    i = cab.index(coluna)
    de = {i: c for c, i in sugerir(cab).items()}.get(i)
    vals = [texto(l[i]) for l in linhas[h + 1:] if i < len(l) and texto(l[i])]
    dif = set(vals)
    n = sem_acento(coluna)
    livre = de in ('servicos', 'interesse', 'situacao') and n in [sem_acento(x) for x in CAMPOS[de][2].split('|')]
    if sem_nomes(cab) or SENSIVEL.search(n) or any(parece_dado(x) for x in dif) or not livre and (de in ('nome', 'telefone', 'email', 'nascimento', 'responsavel', 'observacao', 'motivo') or PESSOAL.search(n) or len(dif) > 30):
        raise Erro('Essa coluna pode ter dado de pessoa. Não mostro os valores.')
    if not livre and not confirmado:
        raise Erro('Não reconheci essa coluna. Pergunte se ela tem nome ou outro dado de pessoa. Se não tiver, rode de novo com --sem-dado-pessoal.')
    conta = Counter(vals).most_common()
    mostra = [(v, q) for v, q in conta if livre or q >= 3][:60]
    for v, q in mostra:
        print(f'{q}x {v[:80]}')
    print(f'{len(dif)} valores diferentes' + (f', {len(dif) - len(mostra)} não mostrados' if len(mostra) < len(dif) else ''))


# ---------- preparar

def converter(l, idx, fmt, sep, cfg, tipo, ddd=''):
    r, avisos = {}, []
    for campo, i in idx.items():
        v = l[i] if i < len(l) else None
        t, classe = texto(v), CAMPOS[campo][1]
        if t == '' or t in ('-', '--', '#N/A', '#N/D', '#REF!', 'N/A'):
            continue
        titulo = CAMPOS[campo][0]
        if classe in ('data', 'nascimento'):
            d = ler_data(v, fmt, classe == 'nascimento')
            if not d or (d > HOJE and campo != 'data'):
                if classe == 'nascimento':
                    avisos.append('nascimento inválido, ficou vazio')
                    continue
                return None, f'{titulo}: data que não existe'
            r[campo] = d
        elif classe == 'valor':
            n = ler_valor(v)
            if n is None:
                return None, f'{titulo}: não é um número'
            if n < 0:
                return None, f'{titulo}: negativo (devolução?)'
            r[campo] = n
        elif classe == 'inteiro':
            if not re.fullmatch(r'\d{1,6}', t):
                return None, f'{titulo}: não é um número inteiro'
            r[campo] = int(t)
        elif classe == 'telefone':
            r[campo], av = ler_telefone(v, ddd)
            if av:
                avisos.append(av)
        elif classe == 'servicos':
            partes = [limpar(x) for x in re.split('|'.join(re.escape(s) for s in sep), t)]
            nomes = list({sem_acento(x): x for x in reversed(partes) if x}.values())[::-1]
            if len(nomes) > 10:
                return None, f'{titulo}: mais de 10 na mesma linha'
            if any(len(x) > 80 for x in nomes):
                return None, f'{titulo}: nome com mais de 80 letras'
            r[campo] = ' + '.join(nomes)
        elif classe == 'simnao':
            n = sem_acento(t)
            if n in ('sim', 's', 'x', '1', 'true', 'verdadeiro', 'aceito', 'aceita'):
                r[campo] = 'sim'
            elif n in ('nao', 'n', '0', 'false', 'falso', 'recusou'):
                r[campo] = 'não'
            else:
                avisos.append(f'{titulo}: não é sim nem não, ficou vazio')
        else:
            r[campo] = limpar(t)
            troca = cfg.get('trocar', {}).get(campo, {})
            r[campo] = limpar(str(troca.get(r[campo], r[campo])))
    if r.get('email') and not re.fullmatch(r'[^\s@;,]+@[^\s@;,]+\.[^\s@;,]+', r['email']):
        r['email'] = ''
        avisos.append('e-mail inválido, ficou vazio')
    for c, n in LIMITES.items():
        if len(r.get(c, '')) > n:
            return None, f'{CAMPOS[c][0]}: mais de {n} letras'
    if re.match(r'(sub)?total\b|soma\b', sem_acento(r.get('nome', ''))) and not r.get('telefone') and not r.get('email'):
        return None, 'parece a linha de total da planilha'
    if not r.get('nome') and not r.get('telefone'):
        return None, 'sem nome e sem telefone'
    if tipo == 'historico' and not r.get('data'):
        return None, 'sem a data da compra'
    if tipo == 'resumo' and not (r.get('ultima_visita') or r.get('total_gasto') or r.get('visitas')):
        return None, 'sem última visita, visitas ou total gasto'
    if r.get('data') and r['data'] > HOJE and sem_acento(r.get('situacao', '')) not in ('agendado', 'agendada', 'marcado', 'marcada'):
        return None, 'Data: está no futuro'
    if r.get('primeira_visita') and r.get('ultima_visita') and r['primeira_visita'] > r['ultima_visita']:
        return None, 'primeira visita depois da última'
    if not r.get('telefone') and not r.get('email'):
        avisos.append('sem telefone e sem e-mail: não dá para mandar mensagem')
    return r, avisos


def nao_aconteceu(r):
    return sem_acento(r.get('situacao', '')) in ('faltou', 'falta', 'nao veio', 'desmarcado', 'desmarcada', 'cancelado', 'cancelada', 'agendado', 'agendada', 'marcado', 'marcada')


def comprou(r):
    return bool((r.get('data') and not nao_aconteceu(r)) or (r.get('valor') and not nao_aconteceu(r)) or r.get('visitas') or r.get('ultima_visita') or r.get('primeira_visita') or r.get('total_gasto'))


def chave(r):
    d = re.sub(r'\D', '', r.get('telefone', ''))
    return 't' + d if d else 'e' + r['email'].lower() if r.get('email') else 'n' + sem_acento(r.get('nome', ''))


def reais(n):
    return 'R$ ' + f'{n:,.2f}'.replace(',', '_').replace('.', ',').replace('_', '.')


def mil(n):
    return f'{n:,}'.replace(',', '.')


def aba_modelo(ws, campos, linhas, extra=()):
    ws.append([CAMPOS[c][0] for c in campos] + list(extra))
    for c in ws[1]:
        c.font = Font(bold=True, color='FFFFFF')
        c.fill = PatternFill('solid', fgColor='0F2035')
        c.alignment = Alignment(vertical='center')
    ws.freeze_panes = 'A2'
    for l in linhas:
        ws.append(l)
    for i, c in enumerate(campos, 1):
        letra, classe = get_column_letter(i), CAMPOS[c][1]
        ws.column_dimensions[letra].width = {'nome': 28, 'email': 28, 'telefone': 18, 'servicos': 28, 'observacao': 34, 'motivo': 22}.get(c, 16)
        f = {'data': 'DD/MM/YYYY', 'nascimento': 'DD/MM/YYYY', 'valor': '#,##0.00', 'telefone': '@'}.get(classe)
        if f:
            for cel in ws[letra][1:]:
                cel.number_format = f
    for i, _ in enumerate(extra, len(campos) + 1):
        ws.column_dimensions[get_column_letter(i)].width = 44
    ws.auto_filter.ref = ws.dimensions


def preparar(arq_mapa, saida):
    arq_mapa = Path(arq_mapa)
    try:
        cfg = json.loads(arq_mapa.read_text('utf-8-sig'))
    except (OSError, ValueError):
        raise Erro('Não consegui ler o mapa.json.')
    tipo = cfg.get('tipo')
    if tipo not in TIPOS:
        raise Erro('mapa.json: "tipo" precisa ser ' + ', '.join(TIPOS))
    campos = TIPOS[tipo][1]
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    nomes = ['base-pronta.xlsx', 'linhas-para-conferir.xlsx', 'resumo.txt']
    if any((saida / n).exists() for n in nomes) or list(saida.glob('importar-hoje*.csv')):
        raise Erro(f'A pasta {saida} já tem um resultado. Use uma pasta nova para não apagar o anterior.')

    boas, ruins, avisos, lidas = [], [], [], 0
    for fonte in cfg.get('fontes') or []:
        abas = abrir(fonte['arquivo'])
        aba = fonte.get('aba') or next(iter(abas))
        if aba not in abas:
            raise Erro(f'A planilha não tem a aba "{aba}". Abas: ' + ', '.join(abas))
        linhas, h = abas[aba], int(fonte.get('linha_cabecalho', 1)) - 1
        if not 0 <= h < len(linhas):
            raise Erro(f'A aba "{aba}" não tem a linha {h + 1}.')
        cab = [texto(c) for c in linhas[h]]
        idx = {}
        for campo, col in (fonte.get('colunas') or {}).items():
            if campo not in campos:
                raise Erro(f'O modelo "{tipo}" não tem o campo "{campo}". Campos: ' + ', '.join(campos))
            if cab.count(col) != 1:
                raise Erro(f'A coluna "{col}" ' + ('aparece mais de uma vez: dê nomes diferentes.' if col in cab else 'não existe nessa linha.' + ('' if sem_nomes(cab) else ' Colunas: ' + ', '.join(c for c in cab if c))))
            idx[campo] = cab.index(col)
        if 'nome' not in idx and 'telefone' not in idx:
            raise Erro('Falta ligar a coluna do nome ou a do telefone.')
        fmt = fonte.get('formato_data')
        if fmt not in FORMATOS:
            datas = [l[i] for c, i in idx.items() if CAMPOS[c][1] in ('data', 'nascimento') for l in linhas[h + 1:] if i < len(l)]
            fmt = formato_das_datas(datas)
            if fmt in ('DUVIDA', 'MISTURADO'):
                raise Erro('Não dá para saber se as datas são dia/mês ou mês/dia. Pergunte à pessoa e ponha "formato_data": "DMA" ou "MDA".')
        sep = fonte.get('separadores_servicos') or ['+', '|', ';']
        for n, l in enumerate(linhas[h + 1:], h + 2):
            if vazia(l):
                continue
            lidas += 1
            r, a = converter(l, idx, fmt, sep, cfg, tipo, str(fonte.get('ddd_padrao', '')))
            onde = f'{Path(fonte["arquivo"]).name}, {aba}, linha {n}'
            if r is None:
                ruins.append((l, cab, onde, a))
            else:
                boas.append(r)
                avisos += [(r, onde, x) for x in a]
    if not lidas:
        raise Erro('Nenhuma linha com dados. Confira a aba e a linha do cabeçalho.')

    vistas, repetidas, unicas = set(), 0, []
    for r in boas:
        k = json.dumps(r, sort_keys=True, default=str, ensure_ascii=False)
        if k in vistas:
            repetidas += 1
            if cfg.get('remover_repetidas'):
                continue
        vistas.add(k)
        unicas.append(r)
    boas = unicas

    wb = Workbook()
    aba_modelo(wb.active, campos, [[r.get(c) if r.get(c) != '' else None for c in campos] for r in boas])
    wb.active.title = 'Base'
    wb.save(saida / nomes[0])

    if ruins or avisos:
        wb = Workbook()
        ws = wb.active
        ws.title = 'Ficaram de fora'
        ws.append(['Motivo', 'Onde está', 'Linha original'])
        for l, cab, onde, motivo in ruins:
            ws.append([motivo, onde, limpar(' | '.join(f'{c}: {texto(v)}' for c, v in zip(cab, l) if texto(v) and not SENSIVEL.search(sem_acento(c))))])
        wa = wb.create_sheet('Entraram com aviso')
        wa.append(['Aviso', 'Onde está', 'Nome'])
        for r, onde, x in avisos:
            wa.append([x, onde, r.get('nome') or r.get('telefone')])
        for s in wb.worksheets:
            for c, w in zip('ABC', (48, 44, 90)):
                s.column_dimensions[c].width = w
            s.freeze_panes = 'A2'
        wb.save(saida / nomes[1])

    # O CRM de hoje recebe só o histórico de compras, em CSV de até 5.000 linhas (Clientes > Importar).
    hoje = []
    if tipo == 'historico':
        aptas = [r for r in boas if not nao_aconteceu(r)]
        # Mesma pessoa no mesmo dia fica no mesmo arquivo: o CRM junta as linhas dela num atendimento só.
        aptas.sort(key=lambda r: (chave(r), r['data']))
        partes, i = [], 0
        while i < len(aptas):
            f = min(i + 5000, len(aptas))
            while f < len(aptas) and f > i + 1 and (chave(aptas[f]), aptas[f]['data']) == (chave(aptas[f - 1]), aptas[f - 1]['data']):
                f -= 1
            partes.append(aptas[i:f])
            i = f
        cols = [('data', 'data'), ('nome', 'nome'), ('telefone', 'telefone'), ('email', 'email'), ('nascimento', 'nascimento'), ('procedimentos', 'servicos'), ('profissional', 'profissional'), ('valor', 'valor'), ('aceitou_receber', 'aceita_receber')]
        for n, lote in enumerate(partes, 1):
            nome = 'importar-hoje' + (f'-parte-{n}' if len(partes) > 1 else '') + '.csv'
            with open(saida / nome, 'w', encoding='utf-8-sig', newline='') as f:
                w = csv.writer(f, delimiter=';')
                w.writerow([c for c, _ in cols])
                for r in lote:
                    w.writerow([f'{r[c]:.2f}'.replace('.', ',') if c == 'valor' and r.get(c) is not None else texto(r.get(c)) for _, c in cols])
            hoje.append(nome)

    pessoas = {}
    for r in boas:
        p = pessoas.setdefault(chave(r), {'compra': False, 'ult': None, 'nomes': set()})
        p['compra'] |= comprou(r)
        p['nomes'].add(sem_acento(r.get('nome', '')))
        u = r.get('ultima_visita') or (None if nao_aconteceu(r) else r.get('data'))
        if u and (not p['ult'] or u > p['ult']):
            p['ult'] = u
    cli = [p for p in pessoas.values() if p['compra']]
    gasto = sum((r.get('total_gasto') if r.get('total_gasto') is not None else 0 if nao_aconteceu(r) else r.get('valor')) or 0 for r in boas)
    tirou = repetidas if cfg.get('remover_repetidas') else 0
    L = [f'Modelo: {TIPOS[tipo][0]}', f'Linhas lidas: {mil(lidas)}', f'Prontas: {mil(len(boas))}', f'Ficaram de fora: {mil(len(ruins))}']
    if repetidas:
        L.append(f'Linhas repetidas {"retiradas" if tirou else "(entraram, confira se é engano)"}: {mil(repetidas)}')
    L += ['', f'Pessoas diferentes: {mil(len(pessoas))}', f'  Clientes: {mil(len(cli))}', f'  Ainda não compraram: {mil(len(pessoas) - len(cli))}', f'Total gasto: {reais(gasto)}']
    if any(p['ult'] for p in cli):
        fx = [0, 0, 0, 0, 0]
        for p in cli:
            dias = (HOJE - p['ult']).days if p['ult'] else None
            fx[4 if dias is None else 0 if dias <= 90 else 1 if dias <= 180 else 2 if dias <= 365 else 3] += 1
        L += ['Última visita:'] + [f'  {t}: {mil(n)}' for t, n in zip(['até 90 dias', '91 a 180 dias', '181 dias a 1 ano', 'mais de 1 ano', 'sem data'], fx) if n]
    mesmos = sum(1 for k, p in pessoas.items() if k[0] == 't' and len(p['nomes'] - {''}) > 1)
    if mesmos:
        L.append(f'Telefones usados por mais de um nome: {mil(mesmos)} (o CRM junta pelo telefone)')
    cont = lambda xs: sorted({x: xs.count(x) for x in set(xs)}.items(), key=lambda x: -x[1])
    if ruins:
        L += ['', 'Por que ficaram de fora:'] + [f'  {m}: {mil(n)}' for m, n in cont([x[3] for x in ruins])]
    if avisos:
        L += ['', 'Entraram com aviso:'] + [f'  {m}: {mil(n)}' for m, n in cont([x[2] for x in avisos])]
    livres = [CAMPOS[c][0] for c in LIVRES if any(r.get(c) for r in boas)]
    if livres:
        L += ['', f'Atenção: entrou texto livre ({", ".join(livres)}). Confira se não há dado de saúde, CPF ou senha no meio do texto.']
    L += ['', 'Arquivos:'] + [f'  {saida / n}' for n in nomes[:2 if ruins or avisos else 1] + hoje]
    assert lidas == len(boas) + len(ruins) + tirou
    (saida / nomes[2]).write_text('\n'.join(L) + '\n', 'utf-8')
    print('\n'.join(L))


# ---------- modelos

EXEMPLO = {
    'historico': [dict(nome='Maria Souza', telefone='(11) 91234-5678', email='maria@exemplo.com', nascimento=date(1988, 3, 14), data=date(2026, 10, 15), servicos='Corte + Coloração', profissional='Ana', valor=350.0, situacao='Realizado', origem='Instagram', aceita_receber='sim'),
                  dict(nome='Maria Souza', telefone='(11) 91234-5678', data=date(2026, 12, 2), servicos='Hidratação', profissional='Ana', valor=180.0, situacao='Realizado')],
    'resumo': [dict(nome='Maria Souza', telefone='(11) 91234-5678', email='maria@exemplo.com', nascimento=date(1988, 3, 14), primeira_visita=date(2024, 2, 8), ultima_visita=date(2026, 12, 2), visitas=7, total_gasto=1940.0, servicos='Coloração', profissional='Ana', origem='Instagram', aceita_receber='sim')],
    'leads': [dict(nome='Paula Reis', telefone='(11) 97777-1010', email='paula@exemplo.com', entrada=date(2026, 11, 11), interesse='Coloração', valor_orcamento=350.0, situacao='Perdido', motivo='Achou caro', responsavel='Bia', origem='Indicação', aceita_receber='sim')],
}
EXEMPLO['tudo'] = [EXEMPLO['historico'][0], EXEMPLO['leads'][0]]
AJUDA = {
    'nome': 'Nome da pessoa. Precisa ter o nome ou o telefone.', 'telefone': 'Com DDD. Exemplo: (11) 91234-5678.', 'email': 'Opcional.', 'nascimento': 'Dia/mês/ano. Opcional.',
    'empresa': 'Onde a pessoa trabalha. Opcional.', 'entrada': 'Dia em que a pessoa chegou até você. Dia/mês/ano.', 'data': 'Dia da compra ou do atendimento. Dia/mês/ano.', 'servicos': 'O que a pessoa comprou ou fez. Mais de um? Separe com +.',
    'profissional': 'Quem atendeu. Opcional.', 'valor': 'Quanto a pessoa pagou nesta compra. Só o número: 350,00.', 'primeira_visita': 'Dia da primeira compra. Dia/mês/ano.', 'ultima_visita': 'Dia da última compra. Dia/mês/ano.',
    'visitas': 'Quantas vezes a pessoa comprou ou foi atendida.', 'total_gasto': 'Soma de tudo o que a pessoa já pagou.', 'interesse': 'O que a pessoa queria comprar.', 'valor_orcamento': 'Valor do orçamento que você passou.',
    'situacao': 'Compra: Realizado, Faltou ou Desmarcado. Contato que não comprou: Aberto ou Perdido.', 'motivo': 'Por que não fechou. Exemplo: Achou caro.', 'responsavel': 'Vendedor ou atendente da sua equipe.',
    'origem': 'De onde a pessoa veio. Exemplo: Instagram.', 'etiquetas': 'Separe com vírgula. Exemplo: VIP, Noiva.', 'observacao': 'Anotação curta. Não coloque dados de saúde, CPF nem senha.', 'aceita_receber': 'sim ou não. Vazio: o CRM trata como não informado.',
}


def modelos(saida):
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    for n, (tipo, (titulo, campos)) in enumerate(TIPOS.items(), 1):
        wb = Workbook()
        aba_modelo(wb.active, campos, [])
        wb.active.title = 'Base'
        # Formato das colunas para quem for digitar.
        for i, c in enumerate(campos, 1):
            f = {'data': 'DD/MM/YYYY', 'nascimento': 'DD/MM/YYYY', 'valor': '#,##0.00', 'telefone': '@'}.get(CAMPOS[c][1])
            if f:
                for l in range(2, 1002):
                    wb.active.cell(l, i).number_format = f
        aba_modelo(wb.create_sheet('Exemplo'), campos, [[r.get(c) for c in campos] for r in EXEMPLO[tipo]])
        ws = wb.create_sheet('Como preencher')
        ws.append([titulo])
        ws.append(['Preencha a aba Base. Apague ou deixe em branco o que você não tem. Não mude os nomes das colunas.'])
        ws.append([])
        ws.append(['Coluna', 'O que colocar'])
        for c in campos:
            ws.append([CAMPOS[c][0], AJUDA[c]])
        ws['A1'].font = Font(bold=True, size=14)
        for c in ws[4]:
            c.font = Font(bold=True)
        ws.column_dimensions['A'].width, ws.column_dimensions['B'].width = 24, 90
        wb.save(saida / f'modelo-{n}-{tipo}.xlsx')
    print(f'4 modelos em {saida}')


def main(a):
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding='utf-8')
    try:
        if len(a) >= 2 and a[0] == 'ver':
            ver([x for x in a[1:] if x != '--com-nomes'], '--com-nomes' in a)
        elif len(a) in (5, 6) and a[0] == 'valores' and a[5:] in ([], ['--sem-dado-pessoal']):
            valores(*a[1:5], confirmado=len(a) == 6)
        elif len(a) == 3 and a[0] == 'preparar':
            preparar(a[1], a[2])
        elif len(a) == 2 and a[0] == 'modelos':
            modelos(a[1])
        else:
            print(__doc__)
            return 1
        return 0
    except Erro as e:
        print(f'ERRO: {e}')
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
