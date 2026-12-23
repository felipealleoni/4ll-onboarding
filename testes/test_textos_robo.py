import importlib.util, re, sys, unittest
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[1]
SKILL = RAIZ / 'skills/ensinar-robo'
sp = importlib.util.spec_from_file_location('cfg', SKILL / 'scripts/configuracao.py')
cfg = importlib.util.module_from_spec(sp); sp.loader.exec_module(cfg)
def ler(nome): return (SKILL / nome).read_text('utf-8')
ARQUIVOS = sorted(p.relative_to(SKILL).as_posix() for p in SKILL.rglob('*') if p.is_file() and '__pycache__' not in p.parts)


class Textos(unittest.TestCase):
    def test_cabecalho(self):
        t = ler('SKILL.md'); topo = t.split('---')[1]
        self.assertIn('\nname: ensinar-robo\n', topo)
        d = re.search(r'^description: (.+)$', topo, re.M)[1]; self.assertLessEqual(len(d), 1024)
        for pedido in ('ensina o robô', 'configura o robô', 'preço'): self.assertIn(pedido, d)
        self.assertLessEqual(len(t.splitlines()), 200)

    def test_arquivos_citados_existem(self):
        for nome in ARQUIVOS:
            for citado in re.findall(r'(?:referencias|scripts)/[\w-]+\.(?:md|py)', ler(nome)): self.assertIn(citado, ARQUIVOS, nome)
        for nome in ARQUIVOS: self.assertIn(f'`{nome}`', ler('SKILL.md'), 'falta na lista de baixar')

    def test_palavras_proibidas(self):
        proibidas = ['\u2014', '\u2013', 'service_role', 'eyJ']
        for p in [SKILL / n for n in ARQUIVOS] + list((RAIZ / 'testes/formato').iterdir()) + [RAIZ / 'README.md']:
            t = p.read_text('utf-8').lower()
            for x in proibidas: self.assertNotIn(x.lower(), t, p.name)
            self.assertNotRegex(t, r'\bsk-', p.name)

    def test_limites_iguais(self):
        vistos = {}
        for campo, limite in re.findall(r'^\| `([\w.]+)` \|.*\| ([^|]*) \|$', ler('referencias/formato.md'), re.M):
            itens, letras = re.search(r'(\d+) itens', limite), re.search(r'(\d+) letras', limite)
            if itens: vistos[campo] = int(itens[1])
            if letras: vistos[campo + '.texto' if itens else campo] = int(letras[1])
        self.assertEqual(vistos, cfg.LIMITES)

    def test_formato_cobre_todos_os_campos(self):
        t = ler('referencias/formato.md')
        for tipo in (*cfg.TIPOS, *cfg.TONS, *cfg.TAMANHOS, *cfg.EMOJIS, *cfg.PAPEIS): self.assertIn(f'`{tipo}`', t)
        self.assertIn('de 5 a 480', t); self.assertIn('9999999.99', t)

    def test_uma_pergunta_por_fala(self):
        """Pergunta dupla confunde quem responde pelo chat: cada fala pronta traz uma só."""
        for nome in ('SKILL.md', 'referencias/entrevista.md', 'referencias/conversas.md', 'referencias/objecoes.md'):
            for fala in re.findall(r'"([^"\n]*\?)[^"\n]*"', ler(nome)):
                self.assertEqual(fala.count('?'), 1, (nome, fala))
                self.assertIsNone(re.search(r' e (?:como|o que|quem|quanto|quando) ', fala), (nome, fala))

    def test_tipos_de_objecao(self):
        linhas = re.findall(r'^\| `(\w+)` \|', ler('referencias/objecoes.md'), re.M); self.assertEqual(linhas, list(cfg.TIPOS))

    def test_trinta(self):
        teste = ler('referencias/entrevista.md').split('## Teste com 30 perguntas')[1]
        self.assertEqual(sum(int(n) for n in re.findall(r'^\| [^|]+ \| (\d+) \|', teste, re.M)), 30)

    def test_marcas_do_programa_sao_conhecidas(self):
        sp = importlib.util.spec_from_file_location('conv', SKILL / 'scripts/conversas.py')
        conv = importlib.util.module_from_spec(sp); sys.modules['conv'] = conv; sp.loader.exec_module(conv)
        for marca in {m for _, m in conv.TROCAS} | {'[nome]', '[data]'}: self.assertRegex(marca, cfg.ESCONDIDO)

    def test_exemplo_do_formato_passa(self):
        import json
        self.assertEqual(cfg.validar(json.loads(ler('referencias/formato.md').split('```json')[1].split('```')[0])), [])

    def test_comandos_citados(self):
        for nome in ('SKILL.md', 'referencias/conversas.md'):
            for c in re.findall(r'(conversas|configuracao)\.py (\w+)', ler(nome)): self.assertIn(c[1], {'conversas': ('ver', 'preparar'), 'configuracao': ('conferir', 'resumo')}[c[0]])


if __name__ == '__main__': unittest.main()
