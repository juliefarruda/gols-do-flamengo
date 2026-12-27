# Roda uma vez: python -I importar-antigo.py  (gera dados/antigo.json, 2014 a 2024)
# Fonte: https://github.com/adaoduque/Brasileirao_Dataset (CC BY 4.0), com nomes unificados.
import csv, io, json, urllib.request
from pathlib import Path

BASE = 'https://raw.githubusercontent.com/adaoduque/Brasileirao_Dataset/master/'
NOMES = dict(par.split('=') for par in '''
Ayrton Lucas Dantas de Medeiros=Ayrton Lucas;Gabriel Barbosa=Gabigol;Gabriel Barbosa Almeida=Gabigol
Victor Vinícius Coelho Santos=Vitinho;Éverton Cardoso da Silva=Éverton Cardoso;Gerson Santos da Silva=Gerson
Michael Richard Delgado de Oliveira=Michael;Lorran Lucas Pereira de Souza=Lorran;Gustavo Henrique Vernes=Gustavo Henrique
Diego Ribas=Diego;Elton Rodrigues Brandão=Élton;Márcio Rodrigues Araújo=Márcio Araújo;Mário Sérgio Santos Costa=Marinho
Jorge Marco de Oliveira Moraes=Jorge;Marcelo Augusto Mathias da Silva=Marcelo;Marcelo Cirino da Silva=Marcelo Cirino
Marcos Rogério Ricci Lopes=Pará;Wallace Reis da Silva=Wallace;Ederson Honorato Campos=Ederson;Kayke Moreno=Kayke
Lázaro Vinícius=Lázaro;Lincoln Corrêa dos Santos=Lincoln;Luiz Antônio de Souza Soares=Luiz Antônio
Luiz Fernando Pereira da Silva=Fernandinho;Luiz Rhodolfo Dini Gaioto=Rhodolfo;Natan Bernardo de Souza=Natan
Nixon Darlanio Reis Cardoso=Nixon;Renê Rodrigues Martins=Renê;Rodinei de Almeida=Rodinei;Wesley França=Wesley
Pablo Marí Villar=Pablo Marí
'''.replace('\n', ';').strip(';').split(';'))

def ler(nome):
    return list(csv.DictReader(io.StringIO(urllib.request.urlopen(BASE + nome).read().decode('utf-8'))))

gols = {}
for g in ler('campeonato-brasileiro-gols.csv'):
    gols.setdefault(g['partida_id'], []).append(g)

jogos, avisos = [], []
for m in ler('campeonato-brasileiro-full.csv'):
    d, mes, ano = m['data'].split('/')
    # o campeonato de 2020 terminou em fevereiro de 2021
    temporada = 2020 if ano == '2021' and int(mes) <= 2 else int(ano)
    casa = m['mandante'] == 'Flamengo'
    if not 2014 <= temporada <= 2024 or not (casa or m['visitante'] == 'Flamengo'):
        continue
    f, a = int(m['mandante_Placar']), int(m['visitante_Placar'])
    if not casa:
        f, a = a, f
    lista = []
    for i, g in enumerate(gols.get(m['ID'], [])):
        minuto, _, extra = g['minuto'].partition('+')
        nome = g['atleta'].strip()
        lista.append({'id': f"a{m['ID']}_{i}", 'pro': g['clube'] == 'Flamengo', 'contra': g['tipo_de_gol'] == 'Gol Contra',
                      'min': int(minuto), 'quem': NOMES.get(nome, nome), 'lance': 'Penalty' if g['tipo_de_gol'] == 'Penalty' else ''})
    pro = sum(g['pro'] for g in lista)
    if pro != f or len(lista) - pro != a:
        avisos.append(f"{m['data']}: placar {f} x {a}, autores {pro} x {len(lista) - pro}")
    jogos.append({'id': 'a' + m['ID'], 't': str(temporada), 'data': f'{ano}-{mes}-{d}', 'casa': casa, 'f': f, 'a': a,
                  'adv': m['visitante'] if casa else m['mandante'], 'gols': lista})

jogos.sort(key=lambda j: j['data'])
Path(__file__).with_name('dados').joinpath('antigo.json').write_text(
    json.dumps(jogos, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
por_ano = {}
for j in jogos:
    por_ano[j['t']] = por_ano.get(j['t'], 0) + 1
print('jogos por temporada', por_ano)
print('avisos', len(avisos), *avisos, sep='\n')
