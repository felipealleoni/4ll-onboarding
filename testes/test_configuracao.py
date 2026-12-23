import contextlib, importlib.util, io, json, tempfile, time, unittest
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[1]
sp = importlib.util.spec_from_file_location('cfg', RAIZ / 'skills/ensinar-robo/scripts/configuracao.py')
cfg = importlib.util.module_from_spec(sp); sp.loader.exec_module(cfg)
FORMATO = RAIZ / 'testes/formato'
def ler(nome): return json.loads((FORMATO / f'{nome}.json').read_text('utf-8'))
def trocar(obj, caminho, valor):
    *meio, fim = [int(p) if p.isdigit() else p for p in caminho.split('.')]
    for p in meio: obj = obj[p]
    obj[fim] = valor
def campos(obj): return [c for c, _ in cfg.validar(obj)]


class Configuracao(unittest.TestCase):
    def com(self, caminho, valor, base='valido-salao'):
        o = ler(base); trocar(o, caminho, valor); return o

    def test_validos(self):
        for n in ('valido-salao', 'valido-loja', 'valido-servico', 'valido-clinica'): self.assertEqual(cfg.validar(ler(n)), [], n)
        self.assertEqual(cfg.validar({'versao': 1}), [])

    def test_invalidos(self):
        casos = ler('invalidos'); self.assertGreater(len(casos), 90)
        for c in casos: self.assertEqual(campos(self.com(*c['trocar'], base=c['base'])), [c['campo']], c['nome'])

    def test_no_limite_passa(self):
        for caminho, valor in {'negocio': {'nunca_prometer': ['a' * 160] * 9, 'por_que': 'a' * 60}, 'procedimentos.0.preco': 9999999.99, 'procedimentos.0.duracao_min': 480,
                               'robo.nome': 'a' * 60,
                               'voz': {'tom': 'proximo', 'tamanho': 'curta', 'emoji': 'nunca', 'usa': ['a' * 40] * 15, 'evita': ['b' * 40] * 15, 'cumprimento': 'a' * 200, 'exemplos': ['a' * 200] * 3}, 'base_conhecimento': [{'titulo': f'T{i}', 'conteudo': 'x' * 4000} for i in range(60)], 'procedimentos.1.preco': 0.01}.items():
            self.assertEqual(campos(self.com(caminho, valor)), [], caminho)

    def test_emoji_conta_como_no_servidor(self):
        self.assertEqual(campos(self.com('robo.nome', '😊' * 30)), []); self.assertEqual(campos(self.com('robo.nome', '😊' * 31)), ['robo.nome'])

    def test_dinheiro(self):
        for t in ('R$ 90', 'R$1.200,00', '90 reais', '200 conto', 'noventa reais', 'sai 89,90 no pix', 'uns 2 mil reais'): self.assertEqual(campos(self.com('objecoes.0.resposta', t)), ['objecoes[0].resposta'], t)
        for t in ('em até 3 vezes', '24 horas', 'desde 2014', 'resultados reais', 'mede 1,75 m', 'às 14:30', 'mais de 1.200 clientes'): self.assertEqual(campos(self.com('objecoes.0.resposta', t)), [], t)
        self.assertEqual(campos(self.com('base_conhecimento.0.conteudo', 'Entrega por R$ 15')), [])

    def test_dinheiro_sem_a_palavra_reais(self):
        for t in ('custa 150', 'custa 150 no pix', 'sai por 90.', 'fica 250 à vista', '3x de 90', '3 vezes de 90', 'a partir de 350', 'cobramos 80 por hora', 'uns 150 no pix', 'o valor: 150',
                  'preço de 1.200', 'custa uns 200 a sessão', 'faço por 90, com lavagem', 'um real de desconto', 'custa 1 real', '10 real'):
            self.assertEqual(campos(self.com('objecoes.0.resposta', t)), ['objecoes[0].resposta'], t)
        for t in ('um real diferencial', 'a partir de 18 anos', 'a partir de 2014', 'a partir das 14h', 'fica 3 quadras depois', 'sai às 14', 'por 2 anos', '3x por semana', '2 vezes de 10 minutos',
                  'fica na rua 150', 'custa 2 horas de trabalho', 'valor em até 12 vezes', 'garantia de 90 dias', 'pronto em 15 minutos', 'fica 40 por cento menor', 'atende por 30, 40 minutos',
                  'preço de 3 itens juntos', 'por 100% de cuidado', 'mais de 200 clientes'):
            self.assertEqual(campos(self.com('objecoes.0.resposta', t)), [], t)

    def test_objecao_pela_metade(self):
        """O dono ainda não sabe a resposta: a ficha é guardada e vira pendência."""
        o = self.com('objecoes.0', {'tipo': 'preco', 'nome': 'Achou caro'}); self.assertEqual(cfg.validar(o), [])
        self.assertEqual(cfg.faltas(o), ['como o cliente fala a objeção "Achou caro"', 'a resposta para a objeção "Achou caro"'])
        self.assertIn('O robô responde: falta definir. Até lá, ele não usa esta ficha.', cfg.resumo(o))
        for chave in ('tipo', 'nome'):
            o = ler('valido-salao'); del o['objecoes'][0][chave]; self.assertEqual(campos(o), [f'objecoes[0].{chave}'])

    def test_faltas_do_essencial(self):
        for n in ('valido-salao', 'valido-loja', 'valido-servico', 'valido-clinica'): self.assertEqual(cfg.faltas(ler(n)), [], n)
        self.assertEqual(len(cfg.faltas({'versao': 1})), 7)
        for caminho, vazio, dito in (('robo', {'nome': ' '}, 'nome do robô'), ('procedimentos', [], 'produtos e serviços'), ('horario.janelas', [], 'horário'), ('base_conhecimento', [], 'perguntas comuns'),
                                     ('voz', {'tom': 'formal'}, 'jeito de falar'), ('negocio.nunca_prometer', [], 'nunca pode prometer'), ('objecoes', [], 'objeções')):
            f = cfg.faltas(self.com(caminho, vazio)); self.assertEqual(len(f), 1, f); self.assertIn(dito, f[0])
        f = cfg.faltas(self.com('negocio.urgencia', 'Ligue para a clínica na hora.')); self.assertEqual(len(f), 2, f); self.assertIn('telefone', f[0]); self.assertIn('"Urgência"', f[1])

    def test_texto_enorme_nao_trava(self):
        for t in ('1' * 8000, '1.' * 4000, '1,0' * 3000, 'mil ' * 2000, '[' * 8000, 'custa ' * 1500, 'custa ' + '1' * 8000, 'valor' + ' ' * 8000, 'custa ' + 'uns ' * 2000, '1 ' * 4000, '3x de ' * 1500, 'a partir de ' * 700, 'um real ' * 1000, '10' + ' ' * 8000):
            antes = time.perf_counter(); cfg.DINHEIRO.search(t); cfg.ESCONDIDO.search(t); self.assertLess(time.perf_counter() - antes, 0.3, t[:6])

    def test_junta_todos_os_erros(self):
        o = self.com('robo.nome', ''); trocar(o, 'voz.tom', 'x'); trocar(o, 'procedimentos.0.preco', 0); self.assertEqual(sorted(campos(o)), ['procedimentos[0].preco', 'robo.nome', 'voz.tom'])

    def test_tipo_errado_nao_quebra(self):
        for v in (None, [], 'x', 3, True): self.assertEqual(campos(v), ['(raiz)'])
        for chave in ler('valido-salao'):
            for v in ('x', 3, {'a': [1]}, [None], [[]], None, True): cfg.validar(self.com(chave, v))
        self.assertEqual(campos(self.com('procedimentos.0.nome', None))[0], 'procedimentos[0].nome')
        self.assertEqual(campos(json.loads('{"versao": 1, "procedimentos": [{"nome": "x", "preco": NaN}]}')), ['procedimentos[0].preco'])

    def test_resumo(self):
        r = cfg.resumo(ler('valido-salao')); linhas = [l.strip() for l in r.splitlines()]
        for l in ('Coloração: a partir de R$ 350,00. O robô informa.', 'Corte: R$ 89,90. O robô informa.', 'Luzes: a partir de R$ 520,00. O robô não informa o valor.',
                  'Penteado para festa: sem preço. O robô não fala valor.', 'Preço do penteado para festa', 'Terça: das 09:00 às 19:00'): self.assertIn(l, linhas)
        for n in ('valido-salao', 'valido-loja', 'valido-servico', 'valido-clinica'):
            r = cfg.resumo(ler(n))
            for ruim in ('null', 'None', 'true', 'True', '{', '['): self.assertNotIn(ruim, r)
            self.assertNotRegex(r, r'[a-z]_[a-z]')
        self.assertIn('1.234.567,80', cfg.resumo(self.com('procedimentos.0.preco', 1234567.8)))
        self.assertTrue(cfg.resumo({'versao': 1}))

    def test_resumo_fala_como_o_dono(self):
        """Pontos que confundiram a pessoa nos ensaios."""
        r = cfg.resumo(self.com('horario.janelas', [{'dia': d, 'inicio': '08:00', 'fim': '18:00'} for d in range(1, 6)]))
        self.assertIn('Fechado: sábado, domingo', r); self.assertNotIn('(tipo:', r)
        self.assertIn('mensagens um pouco mais explicadas', cfg.resumo(self.com('voz.tamanho', 'normal')))
        for minutos, dito in ((45, '45 minutos'), (60, '1 hora'), (90, '1 hora e 30 minutos'), (240, '4 horas')):
            self.assertIn(f'Dura {dito}.', cfg.resumo(self.com('procedimentos.0.duracao_min', minutos)))

    def test_resumo_mostra_tudo_que_foi_escrito(self):
        """O dono aprova pelo resumo: nenhum texto livre pode ficar escondido."""
        def textos(v, chave=''):
            if isinstance(v, dict): return [t for k, x in v.items() for t in textos(x, k)]
            if isinstance(v, list): return [t for x in v for t in textos(x, chave)]
            return [v] if isinstance(v, str) and chave not in ('fuso', 'preco_tipo', 'tipo', 'papel', 'tom', 'tamanho', 'emoji', 'tratamento', 'unidade', 'excecoes', 'revisar_em') else []
        for n in ('valido-salao', 'valido-loja', 'valido-servico', 'valido-clinica'):
            r = cfg.resumo(ler(n))
            for t in textos(ler(n)): self.assertIn(t, r)

    def test_comandos(self):
        def rodar(*a):
            with contextlib.redirect_stdout(io.StringIO()) as s: return cfg.main(list(map(str, a))), s.getvalue()
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'c.json'
            codigo, dito = rodar('conferir', FORMATO / 'valido-salao.json'); self.assertEqual(codigo, 0); self.assertIn('Tudo certo', dito)
            p.write_text(json.dumps(self.com('robo.nome', '')), 'utf-8-sig'); codigo, dito = rodar('conferir', p); self.assertEqual(codigo, 1); self.assertIn('robo.nome', dito)
            self.assertEqual(rodar('resumo', p)[0], 1)
            for ruim in (b'{"versao": 1,', b'\xff\xfe\x00', b'', b'[' * 100000):
                p.write_bytes(ruim); codigo, dito = rodar('conferir', p); self.assertEqual(codigo, 1); self.assertNotIn('Traceback', dito); self.assertEqual(len(dito.strip().splitlines()), 1)
            self.assertEqual(rodar('conferir', Path(t) / 'nao.json')[0], 1)
            p.write_text('{"versao": 1}', 'utf-8'); codigo, dito = rodar('conferir', p); self.assertEqual(codigo, 0); self.assertNotIn('Tudo certo', dito); self.assertIn('Ainda falta (7)', dito); self.assertIn('- o horário', dito)
            for escrito in ('1.200', '89.900'):
                p.write_text('{"versao": 1, "procedimentos": [{"nome": "Luzes", "preco": %s}]}' % escrito, 'utf-8'); codigo, dito = rodar('conferir', p)
                self.assertEqual(codigo, 1); self.assertIn('procedimentos[0].preco', dito); self.assertIn(f'escreva {escrito.replace(".", "")}', dito)
            p.write_text('{"versao": 1, "procedimentos": [{"nome": "Luzes", "preco": 89.90}]}', 'utf-8'); self.assertEqual(rodar('conferir', p)[0], 0)


if __name__ == '__main__': unittest.main()
