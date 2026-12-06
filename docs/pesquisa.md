# Pecuária bovina e desmatamento nos municípios do Pará (2008–2023)

Tema: Desmatamento e uso da terra (Tema 1)
Autor: Caio Freitas Barbosa — Ciência da Computação, CESUPA

## Tema e justificativa

O Pará lidera o desmatamento anual da Amazônia Legal na maior parte da série
PRODES recente, e a conversão de floresta em pastagem é apontada pela literatura
como o principal vetor desse processo. Ao mesmo tempo, o desmatamento não se
distribui de forma homogênea: concentra-se em alguns municípios do sudeste e
sudoeste do estado. Entender se a expansão do rebanho acompanha essa distribuição
e em que ordem temporal os dois fenômenos ocorrem ajuda a qualificar o debate
sobre políticas de controle.

## Pergunta de pesquisa

Entre 2008 e 2023, a expansão da pecuária bovina explica a distribuição e a
dinâmica do desmatamento nos municípios do Pará?

- Recorte espacial: os 144 municípios do Pará
- Recorte temporal: 2008–2023 (anos PRODES); rebanho de 2007–2023 para permitir
  o cálculo de variação no primeiro ano
- Unidade de análise: município × ano

## Hipóteses (versão inicial — registrada em 2026-12-05, antes da coleta)

| Hipótese | Variáveis envolvidas | Dataset(s) | O que a sustentaria | O que a refutaria |
|---|---|---|---|---|
| H1 — Municípios com maior crescimento do rebanho bovino no período tiveram maior desmatamento acumulado | Variação do rebanho 2008–2023 (cabeças); desmatamento acumulado (km²) | PRODES + PPM | Associação positiva clara entre as variáveis entre os municípios | Associação fraca, nula ou negativa |
| H2 — O desmatamento é concentrado: os 10 municípios que mais desmataram respondem por mais de 50% do total do estado | Desmatamento acumulado por município; participação no total estadual | PRODES | Top 10 com participação > 50% | Top 10 com participação ≤ 50% |
| H3 — O desmatamento antecede a expansão do rebanho: o incremento em t se associa mais à variação do rebanho em t+1/t+2 do que em t | Incremento de desmatamento em t (km²); variação do rebanho em t, t+1, t+2 | PRODES + PPM | Associação defasada mais forte que a contemporânea | Associação contemporânea igual ou mais forte, ou nenhuma associação |

Revisões de hipóteses serão adicionadas abaixo, sem apagar esta versão.

## Datasets

### D1 — PRODES Amazônia (INPE)

| Campo | Valor |
|---|---|
| Órgão | Instituto Nacional de Pesquisas Espaciais (INPE) |
| Link | Tabela municipal do PRODES Digital: http://www.dpi.inpe.br/prodesdigital/tabelatxt.php?ano=2024&estado=PA&ordem=MUNICIPIO&type=tabela&output=txt (portal: https://terrabrasilis.dpi.inpe.br) |
| Data de acesso | 2026-12-05 |
| Licença | Creative Commons Atribuição-CompartilhaIgual 4.0 (CC BY-SA 4.0), conforme https://terrabrasilis.dpi.inpe.br/citacoes-e-licenca-de-uso/ |
| Período | Desmatamento até 2000 (estoque) e incrementos anuais de 2001 a 2024; usado: 2008–2023 |
| Granularidade | Município × bioma × ano PRODES (agosto a julho); 7 municípios aparecem em duas linhas (Amazônia e Cerrado) |
| Volume | 151 linhas × 36 colunas (formato largo, uma coluna por ano) |
| Limitações | Detecta apenas corte raso com área mínima de 6,25 ha; não capta degradação; áreas sob nuvem podem ser contabilizadas em anos posteriores; valores com uma casa decimal (0,1 km²) |

### D2 — Pesquisa da Pecuária Municipal, tabela 3939 (IBGE)

| Campo | Valor |
|---|---|
| Órgão | Instituto Brasileiro de Geografia e Estatística (IBGE) |
| Link | https://sidra.ibge.gov.br/tabela/3939 (coleta via API: https://apisidra.ibge.gov.br/values/t/3939/n6/in%20n3%2015/v/105/p/2007-2025/c79/2670) |
| Data de acesso | 2026-12-05 |
| Licença | Dado público de órgão federal, de acesso livre (Lei nº 12.527/2011 e Política de Dados Abertos, Decreto nº 8.777/2016), com citação do IBGE como fonte. Não foi localizado um termo de licença específico do SIDRA |
| Período | Série desde 1974; coletado: 2007–2025 (2007 como base da variação; 2024–2025 só para as defasagens da H3) |
| Granularidade | Município × ano (referência 31/12) |
| Volume | 2.736 registros (144 municípios × 19 anos) × 13 campos |
| Limitações | Dado declaratório, estimado a partir de informantes locais; não informa área de pastagem nem origem do gado; Mojuí dos Campos só tem dados a partir de 2013 (município instalado nesse ano) |

### Como os datasets se conectam

Pela chave código IBGE do município (7 dígitos) + ano. Os 144 códigos são os
mesmos nas duas fontes. Os calendários diferem (ano PRODES: ago–jul; PPM:
31/12); o tratamento dessa diferença, da divisão por bioma e de Mojuí dos
Campos está em `docs/decisoes.md`.

### O que estes dados não conseguem mostrar

Causalidade direta; pastagem efetivamente formada sobre a área desmatada;
deslocamento indireto (o gado pode crescer em um município por desmatamento
em outro).

Também não é possível distinguir desmatamento legal de ilegal. O PRODES mede
o corte raso sem informar se houve autorização de supressão, e um cruzamento
exato entre desmatamento ilegal e expansão do rebanho exigiria ligar, por
imóvel rural, a área desmatada sem autorização ao gado criado ou
comercializado naquele imóvel. Esses dados não estão disponíveis publicamente
em formato que permita essa análise, por isso esta pesquisa trata o
desmatamento total, sem separar sua situação legal.

## Referências

### Bibliografia

ARIMA, E. Y.; RICHARDS, P.; WALKER, R.; CALDAS, M. M. Statistical confirmation
of indirect land use change in the Brazilian Amazon. **Environmental Research
Letters**, v. 6, n. 2, 024010, 2011. DOI: 10.1088/1748-9326/6/2/024010.
— Mostra que a expansão agrícola em áreas já abertas desloca a pecuária para a
fronteira florestal; fundamenta a limitação do deslocamento indireto.

ASSUNÇÃO, J.; GANDOUR, C.; ROCHA, R. Deforestation slowdown in the Brazilian
Amazon: prices or policies? **Environment and Development Economics**, v. 20,
n. 6, p. 697–722, 2015. DOI: 10.1017/S1355770X15000078.
— Mostra o efeito das políticas de controle a partir de 2004 e 2008 sobre o
desmatamento municipal; justifica o início do recorte em 2008.

BARONA, E.; RAMANKUTTY, N.; HYMAN, G.; COOMES, O. T. The role of pasture and
soybean in deforestation of the Brazilian Amazon. **Environmental Research
Letters**, v. 5, n. 2, 024002, 2010. DOI: 10.1088/1748-9326/5/2/024002.
— Com dados municipais da Amazônia Legal, conclui que a expansão de pastagem é
o principal vetor do desmatamento; base para a H1.

MARGULIS, S. **Causas do desmatamento da Amazônia brasileira**. Brasília:
Banco Mundial, 2003.
— Associa o avanço do desmatamento à rentabilidade da pecuária na fronteira;
base para a H1 e a H3.

### Fontes de dados

ASSIS, L. F. F. G. et al. TerraBrasilis: a spatial data analytics
infrastructure for large-scale thematic mapping. **ISPRS International Journal
of Geo-Information**, v. 8, n. 11, 513, 2019. DOI: 10.3390/ijgi8110513.
— Citação indicada pelo INPE para dados obtidos via TerraBrasilis.

INSTITUTO NACIONAL DE PESQUISAS ESPACIAIS (INPE). **PRODES: monitoramento do
desmatamento da floresta amazônica brasileira por satélite** — tabela de
incremento por município, Pará, edição 2024. Disponível em:
http://www.dpi.inpe.br/prodesdigital/prodesmunicipal.php. Acesso em: 5 dez. 2026.

INSTITUTO BRASILEIRO DE GEOGRAFIA E ESTATÍSTICA (IBGE). **Pesquisa da Pecuária
Municipal**: tabela 3939 — efetivo dos rebanhos, por tipo de rebanho. Rio de
Janeiro: IBGE. Disponível em: https://sidra.ibge.gov.br/tabela/3939. Acesso em:
5 dez. 2026.
