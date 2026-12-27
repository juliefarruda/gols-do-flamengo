# Libertadores e Copa do Brasil, lidas das temporadas do Flamengo na Wikipédia em português (CC BY-SA 4.0).
# python -I copas.py --tudo (2014 em diante) ou python -I copas.py (só o ano atual e o anterior). Gera dados/copas.json.
import datetime, json, re, subprocess, sys, unicodedata
from pathlib import Path

AQUI = Path(__file__).parent
SAIDA = AQUI / 'dados' / 'copas.json'
MESES = 'janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro'.split()
NOMES = dict(par.split('=') for par in ('gabi=Gabigol;eduardo=Eduardo da Silva;guerrero=Paolo Guerrero;berrio=Orlando Berrío;'
    'uribe=Fernando Uribe;de arrascaeta=Giorgian De Arrascaeta;isla=Mauricio Isla;andreas=Andreas Pereira;'
    'leo pereira=Léo Pereira;de la cruz=Nicolás de la Cruz;varela=Guillermo Varela;samuel lino=Samuel Dias Lino').split(';'))
TIMES = {'Atlético-PR': 'Athletico-PR', 'Internacional-RS': 'Internacional'}


def nome_do_ano(nome, ano):
    # o mesmo nome curto era de outro jogador em outra época
    if nome == 'Gabriel':
        return 'Gabriel Santana' if ano < 2019 else 'Gabigol'
    if chave(nome) == 'everton':
        return 'Éverton Cardoso' if ano < 2022 else 'Everton Cebolinha'
    return NOMES.get(chave(nome), nome)

def baixa(titulo):
    # curl em vez de urllib: o Python deste PC tem a lista de certificados vencida
    for _ in range(3):
        w = subprocess.run(['curl', '-sSfL', '-A', 'gols-do-flamengo/1.0 (github.com/juliefarruda/gols-do-flamengo)', '-G',
                            'https://pt.wikipedia.org/w/index.php', '--data-urlencode', 'title=' + titulo,
                            '--data-urlencode', 'action=raw'], capture_output=True).stdout.decode('utf-8')
        alvo = re.match(r'\s*#\w+\s*\[\[([^\]#]+)', w)
        if not alvo:
            return w
        titulo = alvo[1]
    return ''

def chave(nome):
    s = unicodedata.normalize('NFD', nome).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z ]', '', s).strip()

def limpa(s):
    s = re.sub(r'<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->', '', s, flags=re.S)
    s = re.sub(r'\{\{\s*[Tt]ooltip\s*\|([^|{}]+)[^{}]*\}\}', r'\1', s)
    s = re.sub(r'\{\{\s*[Ff]utebol ([^|{}]+)[^{}]*\}\}', r'\1', s)
    s = re.sub(r'\{\{[^{}]*\}\}', '', s)
    s = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', s)
    return re.sub(r"<[^>]*>|''+", ' ', s).strip(' ,;·•\t')

def campos(caixa):
    r, nome, nivel = {}, None, 0
    for linha in caixa.split('\n'):
        m = re.match(r'\s*\|\s*([^=|{}\[\]]+?)\s*=(.*)$', linha) if nivel <= 1 else None
        if m:
            nome = m[1].lower(); r[nome] = m[2]
        elif nome:
            r[nome] += '\n' + linha
        nivel += linha.count('{{') - linha.count('}}')
    return r

def autores(texto, pro):
    texto = re.sub(r'<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->', '', texto, flags=re.S).replace('‎', '')
    gols, fim, quem = [], 0, ''
    for m in re.finditer(r'\{\{\s*(gol|gc|pengol)\s*\|((?:[^{}\[\]]|\[\[[^\]]*\]\])*)\}\}', texto, re.I):
        antes = re.split(r'<br\s*/?>|\n', texto[fim:m.start()])[-1]
        fim = m.end()
        nome = limpa(antes)
        if nome:
            quem = nome
        partes = re.split(r'\|(?![^\[]*\]\])', m[2])
        tipo = m[1].lower()
        for i, p in enumerate(partes):
            minuto = re.match(r'\s*(\d+)', p)
            if not minuto:
                continue
            nota = partes[i + 1].lower() if i + 1 < len(partes) else ''
            gols.append({'pro': pro, 'contra': tipo == 'gc' or 'contra' in nota, 'min': int(minuto[1]), 'quem': quem,
                         'lance': 'Penalty' if tipo == 'pengol' or 'pen' in nota else ''})
    return gols

def competicao(cab, titulos):
    for s in [cab.get('competição', '') + cab.get('report', '')] + titulos[::-1]:
        if re.search(r'(?i)sub-\d|feminin', s):
            return None
        if re.search(r'(?i)libertadores', s):
            return 'L'
        if re.search(r'(?i)\bcopa[ _-]do[ _-]brasil', s):
            return 'B'
        if re.search(r'(?i)brasileir|série a|carioca|guanabara|taça rio|supercopa|recopa|mundial|sul-americana|amistos|florida|intercontinental|primeira liga', s):
            return None
    return None

def temporada(ano):
    jogos, avisos, titulos = {}, [], []
    texto = baixa(f'Temporada do Clube de Regatas do Flamengo de {ano}')
    for trecho in re.split(r'(?m)(?=^==|\{\{\s*[Ff]ootball[ _]?box)', texto):
        t = re.match(r'(=+)\s*(.*?)\s*=+\s*\n', trecho)
        if t:
            del titulos[len(t[1]) - 2:]
            titulos += [''] * (len(t[1]) - 2 - len(titulos)) + [t[2]]
            continue
        if not re.match(r'\{\{\s*[Ff]ootball[ _]?box(?![^|\n]*/)', trecho):
            continue
        cab = campos(trecho.split('\n}}')[0])
        c = competicao(cab, titulos)
        placar = re.match(r'\D*?(\d+)\s*[–—\-x]\s*(\d+)', limpa(cab.get('placar', '')))
        data = re.search(r'(\d+)º?\s+de\s+(\w+)(?:\s+de\s+(\d{4}))?', limpa(cab.get('data', '')).replace('[', ''))
        times = [limpa(cab.get('time1', '')), limpa(cab.get('time2', ''))]
        fla = [i for i, n in enumerate(times) if re.match(r'Flamengo(?!\s*-)', n)]
        if not (c and placar and data and fla and data[2].lower() in MESES):
            continue
        i = fla[0]
        dia = f'{data[3] or ano}-{MESES.index(data[2].lower()) + 1:02d}-{int(data[1]):02d}'
        f, a = int(placar[i + 1]), int(placar[2 - i])
        gols = autores(cab.get(f'gols{i + 1}', ''), True) + autores(cab.get(f'gols{2 - i}', ''), False)
        pro = sum(g['pro'] for g in gols)
        if (pro, len(gols) - pro) != (f, a):
            avisos.append(f'{dia} {times[1 - i]}: placar {f} x {a}, autores {pro} x {len(gols) - pro}')
            continue
        for n, g in enumerate(gols):
            nome = g['quem'] or ''
            g['quem'] = nome_do_ano(nome, ano)
            g['id'] = f'w{dia}_{n}'
        jogos[dia] = {'id': f'w{dia}', 't': str(ano), 'c': c, 'data': dia, 'casa': i == 0, 'f': f, 'a': a, 'adv': TIMES.get(times[1 - i], times[1 - i]), 'gols': gols}
    return jogos, avisos

def main():
    hoje = datetime.date.today().year
    brasileirao = {j['data'][:10] for arq in ('antigo.json', 'historico.json')
                   for j in json.loads((AQUI / 'dados' / arq).read_text(encoding='utf-8-sig'))}
    jogos = {j['id']: j for j in json.loads(SAIDA.read_text(encoding='utf-8'))} if SAIDA.exists() else {}
    for ano in range(2014 if '--tudo' in sys.argv else hoje - 1, hoje + 1):
        novos, avisos = temporada(ano)
        # a Wikipédia às vezes deixa um jogo do Brasileirão dentro da seção de uma copa
        novos = {d: j for d, j in novos.items() if d not in brasileirao}
        jogos = {k: j for k, j in jogos.items() if j['data'] not in brasileirao}
        jogos.update({j['id']: j for j in novos.values()})
        print(ano, 'Libertadores', sum(j['c'] == 'L' for j in novos.values()), 'Copa do Brasil', sum(j['c'] == 'B' for j in novos.values()))
        for a in avisos:
            print('  fora:', a)
    SAIDA.write_text(json.dumps(sorted(jogos.values(), key=lambda j: j['data']), ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

if __name__ == '__main__':
    main()
