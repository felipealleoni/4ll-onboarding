import importlib.util, io, json, sys, tempfile, unittest, contextlib
from datetime import date, datetime
from pathlib import Path
from openpyxl import Workbook, load_workbook
RAIZ = Path(__file__).resolve().parents[1] / 'skills' / 'preparar-planilha-crm'
sp = importlib.util.spec_from_file_location('prep', RAIZ / 'scripts/preparar.py'); prep = importlib.util.module_from_spec(sp); sp.loader.exec_module(prep)

def roda(*a):
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        c = prep.main.__wrapped__(list(a)) if hasattr(prep.main, '__wrapped__') else sem_reconfigurar(list(a))
    return c, b.getvalue()
def sem_reconfigurar(a):
    try:
        {'ver': lambda: prep.ver(a[1:]), 'preparar': lambda: prep.preparar(a[1], a[2])}[a[0]](); return 0
    except prep.Erro as e:
        print('ERRO:', e); return 1
def linhas(p, aba=None):
    wb = load_workbook(p); return [list(l) for l in (wb[aba] if aba else wb.active).iter_rows(values_only=True)]

class T(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.d = Path(self.t.name)
    def tearDown(self): self.t.cleanup()
    def xlsx(self, ls, nome='sis.xlsx'):
        wb = Workbook(); [wb.active.append(l) for l in ls]; wb.save(self.d / nome); return str(self.d / nome)
    def mapa(self, **k):
        p = self.d / 'mapa.json'; p.write_text(json.dumps(k, ensure_ascii=False), 'utf-8'); return str(p)

    def test_planilha_baguncada(self):
        a = self.xlsx([['Relatório de atendimentos'], [None], ['Paciente', 'Celular', 'Dt. Nasc.', 'Data do atendimento', 'Procedimento', 'Valor (R$)', 'CPF', 'Prontuário'],
            ['Maria Souza', 5511912345678, '14/03/88', datetime(2026, 10, 15), 'Corte/Coloração', '1.350,00', '123', 'x'],
            ['Maria Souza', '11 91234-5678', None, '02/12/2026', 'Hidratação', 180, '123', 'x'],
            ['João Lima', '98888-7777', None, '20/10/2026', '@Corte', 'R$ 90,00', '', ''],
            ['Ruim', '(11) 98888-7777', None, '31/02/2026', 'Corte', '90', '', ''],
            [None, None, None, '20/10/2026', 'Corte', '90', '', ''],
            ['Troca', '(11) 98888-1111', None, '20/10/2026', 'Corte', '-90,00', '', ''],
            ['Total', None, None, '20/10/2026', None, '1.710,00', None, None], [None] * 8])
        c, s = roda('ver', a); self.assertEqual(c, 0); v = json.loads(s)[0]
        self.assertEqual((v['linha_cabecalho'], v['linhas'], v['formato_data']), (3, 7, 'DMA'))
        self.assertEqual(v['mapa_sugerido'], {'nome': 'Paciente', 'telefone': 'Celular', 'nascimento': 'Dt. Nasc.', 'data': 'Data do atendimento', 'servicos': 'Procedimento', 'valor': 'Valor (R$)'})
        for x in ('Souza', '91234', '5511912', '"123"', '14/03'): self.assertNotIn(x, s)
        m = self.mapa(tipo='historico', fontes=[dict(arquivo=a, linha_cabecalho=3, colunas=v['mapa_sugerido'], formato_data='DMA', separadores_servicos=['+', '/'])])
        c, s = roda('preparar', m, str(self.d / 'out')); self.assertEqual(c, 0, s)
        l = linhas(self.d / 'out/base-pronta.xlsx'); self.assertEqual(len(l), 4)
        self.assertEqual(l[1][:8], ['Maria Souza', '(11) 91234-5678', None, datetime(1988, 3, 14), datetime(2026, 10, 15), 'Corte + Coloração', None, 1350])
        self.assertEqual((l[3][1], l[3][5]), (None, 'Corte'))
        f = linhas(self.d / 'out/linhas-para-conferir.xlsx', 'Ficaram de fora'); self.assertEqual(len(f), 5)
        self.assertEqual([x[0] for x in f[1:]], ['Data: data que não existe', 'sem nome e sem telefone', 'Valor: negativo (devolução?)', 'parece a linha de total da planilha'])
        self.assertNotIn('CPF', str(f)); self.assertIn('Total gasto: R$ 1.620,00', s); self.assertIn('Clientes: 2', s)
        self.assertEqual(linhas(a)[3][0], 'Maria Souza')
        c, s = roda('preparar', m, str(self.d / 'out')); self.assertEqual(c, 1); self.assertIn('já tem um resultado', s)

    def test_tudo_separa_clientes(self):
        p = self.d / 'base.csv'; p.write_bytes('Nome;Telefone;Data;Serviço;Valor;Situação\nAna;11999990000;01/02/2026;Corte;90,00;\nBia;11999990001;;;;\nCaio;11999990002;03/02/2026;Corte;90,00;Faltou\n'.encode('cp1252'))
        m = self.mapa(tipo='tudo', fontes=[dict(arquivo=str(p), colunas=dict(nome='Nome', telefone='Telefone', data='Data', servicos='Serviço', valor='Valor', situacao='Situação'), formato_data='DMA')])
        c, s = roda('preparar', m, str(self.d / 'o')); self.assertEqual(c, 0, s)
        self.assertIn('Clientes: 1', s); self.assertIn('Ainda não compraram: 2', s); self.assertIn('Total gasto: R$ 90,00', s)

    def test_data_em_duvida_pergunta(self):
        p = self.d / 'b.csv'; p.write_text('Nome,Data\nAna,01/02/2026\n', 'utf-8')
        k = dict(arquivo=str(p), colunas=dict(nome='Nome', data='Data'))
        c, s = roda('preparar', self.mapa(tipo='historico', fontes=[k]), str(self.d / 'o')); self.assertEqual(c, 1); self.assertIn('Pergunte', s)

    def test_valores(self):
        for t, e in {'1.940,00': 1940, 'R$ 90': 90, '1.940': 1940, '90.50': 90.5, '1,940.00': None, 'grátis': None, '90,5': 90.5}.items(): self.assertEqual(prep.ler_valor(t), e, t)
        for t, e in {'+351 912 345 678': '+351912345678', '011 3333-4444': '(11) 3333-4444', '5.51199E+12': '', '99999-0000': ''}.items(): self.assertEqual(prep.ler_telefone(t)[0], e, t)

    def test_grande_e_partes(self):
        import time
        p = self.d / 'g.csv'
        with open(p, 'w', encoding='utf-8') as f:
            f.write('Nome;Telefone;Data;Serviço;Valor\n')
            for i in range(50000): f.write(f'P{i // 3};119{i // 3:08d};{1 + i // 3 % 28:02d}/0{1 + i // 3 % 9}/2026;S{i % 5};10,00\n')
        m = self.mapa(tipo='historico', fontes=[dict(arquivo=str(p), colunas=dict(nome='Nome', telefone='Telefone', data='Data', servicos='Serviço', valor='Valor'), formato_data='DMA')])
        t = time.time(); c, s = roda('preparar', m, str(self.d / 'g')); seg = time.time() - t
        self.assertEqual(c, 0, s); self.assertIn('Prontas: 50.000', s); print(f'50.000 linhas em {seg:.1f} s', file=sys.stderr)
        vistos, n = {}, 0
        for a in sorted((self.d / 'g').glob('importar-hoje*.csv')):
            ls = a.read_text('utf-8-sig').splitlines()[1:]; self.assertLessEqual(len(ls), 5000); n += len(ls)
            for k in {tuple(x.split(';')[i] for i in (0, 2)) for x in ls}: self.assertNotIn(k, vistos); vistos[k] = a
        self.assertEqual(n, 50000)

    def test_formula_sem_resultado_avisa(self):
        a = self.xlsx([['Nome', 'Valor'], ['Ana', '=1+1']])
        c, s = roda('ver', a); self.assertEqual(c, 1); self.assertIn('fórmulas sem o resultado', s)

    def test_repetidas_so_saem_com_ordem(self):
        p = self.d / 'r.csv'; p.write_text('Nome;Data;Valor\nAna;15/02/2026;90\nAna;15/02/2026;90\n', 'utf-8')
        k = dict(tipo='historico', fontes=[dict(arquivo=str(p), colunas=dict(nome='Nome', data='Data', valor='Valor'))])
        self.assertIn('Prontas: 2', roda('preparar', self.mapa(**k), str(self.d / 'a'))[1])
        self.assertIn('Prontas: 1', roda('preparar', self.mapa(**k, remover_repetidas=True), str(self.d / 'b'))[1])

    def test_nao_mostra_dado_de_pessoa(self):
        p = self.d / 's.csv'; p.write_text('Ana Prado;11999990000;ana@exemplo.com;Corte\nBia Prado;11999990001;bia@exemplo.com;Corte\n', 'utf-8')
        s = roda('ver', str(p))[1]; self.assertIn('atencao', s)
        for x in ('Prado', '99999', 'ana@'): self.assertNotIn(x, s)
        self.assertNotIn('Silva', prep.mascarar('origem', 'indicação da ana@x.com, Bia Silva 11 99999-0000'))
        self.assertEqual(prep.mascarar('email', 'ana@x.com'), 'a***@x.com')

    def test_valores_da_coluna(self):
        a = self.xlsx([['Nome', 'Serviço', 'OK?', 'CPF', 'Quem'], *[['Ana', 'Corte / Escova', 'sim' if i % 3 else 'faltou', '1', f'Pessoa {i}'] for i in range(40)]])
        def v(c, ok=False):
            b = io.StringIO()
            with contextlib.redirect_stdout(b): prep.valores(a, 'Sheet', '1', c, ok)
            return b.getvalue()
        self.assertIn('40x Corte / Escova', v('Serviço')); self.assertIn('14x faltou', v('OK?', True)); self.assertRaises(prep.Erro, v, 'OK?')
        for c in ('Nome', 'CPF', 'Quem'): self.assertRaises(prep.Erro, v, c, True)

    def test_saude_e_texto_livre(self):
        a = self.xlsx([['Nome', 'Telefone', 'Data', 'Procedimento', 'Tratamento de saúde', 'Gestante', 'Obs'], ['Ana', '11999990000', '15/02/2026', 'Corte', 'x', 'sim', 'é diabética']])
        v = json.loads(roda('ver', a)[1])[0]; self.assertIn('texto_livre', v); self.assertNotIn('diab', str(v))
        self.assertEqual([c['coluna'] for c in v['colunas'] if c.get('sensivel')], ['Tratamento de saúde', 'Gestante'])
        m = v['mapa_sugerido']; self.assertEqual(m['servicos'], 'Procedimento')
        k = lambda mm, d: roda('preparar', self.mapa(tipo='historico', fontes=[dict(arquivo=a, colunas=mm, formato_data='DMA')]), str(self.d / d))[1]
        self.assertIn('texto livre', k(m, 'a')); m.pop('observacao'); self.assertNotIn('texto livre', k(m, 'b'))
        self.assertIn('servicos', prep.sugerir(['Nome', 'Tratamento']))

    def test_na_duvida_esconde(self):
        a = self.xlsx([['Nome', 'Telefone', 'Indicado', 'Volta'], *[['Ana', '11999990000', 'Bia Prado' if i else 'Caio Lima', '01/02/2026'] for i in range(9)]], 'i.xlsx')
        b = io.StringIO()
        self.assertRaises(prep.Erro, prep.valores, a, 'Sheet', '1', 'Indicado')
        with contextlib.redirect_stdout(b): prep.valores(a, 'Sheet', '1', 'Indicado', True)
        self.assertNotIn('Caio', b.getvalue()); self.assertIn('1 não mostrados', b.getvalue())
        self.assertRaises(prep.Erro, prep.valores, a, 'Sheet', '1', 'Volta')
        for c in ('Profissional', 'Médico', 'Vendedor'):
            a2 = self.xlsx([['Nome', 'Telefone', c], *[['Ana', '11999990000', 'Bia Prado']] * 9], 'p.xlsx')
            self.assertRaises(prep.Erro, prep.valores, a2, 'Sheet', '1', c, True)
        p = self.d / 'l.csv'; p.write_text('Ana Prado;Corte;Contato;11999990000\nBia Prado;Corte;x;11999990001\n', 'utf-8')
        s = roda('ver', str(p))[1]
        for x in ('Prado', '99999', 'Corte', 'exemplos'): self.assertNotIn(x, s)
        c, s = roda('preparar', self.mapa(tipo='leads', fontes=[dict(arquivo=str(p), colunas=dict(nome='Nome'))]), str(self.d / 'l')); self.assertEqual(c, 1); self.assertNotIn('Prado', s)

    def test_ddd_padrao(self):
        self.assertEqual(prep.ler_telefone('96666-2020', '11'), ('(11) 96666-2020', None))
        self.assertEqual(prep.ler_telefone('96666-2020', 'x')[0], ''); self.assertEqual(prep.ler_telefone('(21) 96666-2020', '11')[0], '(21) 96666-2020')

    def test_formula_escondida_no_texto(self):
        for t in ('=  =CMD()', '+ @x', '- =1'): self.assertNotRegex(prep.limpar(t), r'^[\s=@+\-]')
        p = self.d / 'f.csv'; p.write_text('Nome;Data;Situação\n= =1+1;15/02/2026;OK\n', 'utf-8')
        m = self.mapa(tipo='historico', trocar={'situacao': {'OK': '=2+2'}}, fontes=[dict(arquivo=str(p), colunas=dict(nome='Nome', data='Data', situacao='Situação'))])
        c, s = roda('preparar', m, str(self.d / 'f')); self.assertEqual(c, 0, s)
        for l in load_workbook(self.d / 'f/base-pronta.xlsx').active.iter_rows():
            for x in l: self.assertNotEqual(x.data_type, 'f')

    def test_modelos_voltam_iguais(self):
        for n, tipo in enumerate(prep.TIPOS, 1):
            a = str(RAIZ / f'modelos/modelo-{n}-{tipo}.xlsx')
            v = [x for x in json.loads(roda('ver', a)[1]) if x['aba'] == 'Exemplo'][0]
            self.assertEqual({k: v['mapa_sugerido'].get(k) for k in prep.TIPOS[tipo][1]}, {k: prep.CAMPOS[k][0] for k in prep.TIPOS[tipo][1]}, tipo)
            c, s = roda('preparar', self.mapa(tipo=tipo, fontes=[dict(arquivo=a, aba='Exemplo', colunas=v['mapa_sugerido'])]), str(self.d / tipo)); self.assertEqual(c, 0, s)
            self.assertIn('Ficaram de fora: 0', s)

if __name__ == '__main__': unittest.main()
