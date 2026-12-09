# Busca de código no GitHub

O programa usa busca ingênua ou KMP para procurar um texto nas cópias locais de repositórios do GitHub.

## Instalação e execução

Na raiz do projeto, use Python 3.10 ou mais recente e Git no `PATH`. Se `git --version` falhar, instale o Git. [Downloads do Git](https://git-scm.com/downloads)

```sh
python -m busca add https://github.com/brazilian-utils/python
python -m busca add https://github.com/BrasilAPI/BrasilAPI
python -m busca add https://github.com/turicas/rows
python -m busca list
python -m busca search "import os" --algorithm kmp
python -m busca search "import os" --algorithm naive
```

`add` usa a URL HTTPS de um repositório público e clona o ramo padrão com `--depth=1`. As cópias e o cadastro ficam em `~/.busca-github`. Use `BUSCA_HOME` ou `python -m busca --home ./meu-corpus list` para escolher outro diretório.

`search` funciona offline e usa KMP por padrão. A busca é literal, diferencia maiúsculas de minúsculas e inclui ocorrências sobrepostas. Use aspas em padrões com espaços. Se o padrão começar com hífen, use `search -- "-exemplo"`. Padrões vazios ou com quebras de linha são rejeitados.

### Saída

A saída tem o formato `proprietário/repo:caminho:linha:coluna: conteúdo`. Linhas e colunas começam em 1. Cada ponto de código Unicode ocupa uma coluna e CRLF conta como uma quebra. No fim aparecem os totais por arquivo com resultado, por repositório e por corpus, além das contagens de arquivos e de comparações. Caracteres de controle são escapados na exibição.

O Git lista os arquivos versionados. Links, submódulos, arquivos com NUL, UTF-8 inválido ou erro de leitura contam como ignorados. Se um índice estiver inacessível, a busca continua nos outros repositórios e retorna `1`. Uma consulta concluída retorna `0`, inclusive quando não há ocorrências. O código `2` indica argumentos inválidos.

## Testes automatizados

```sh
python -m unittest discover -v
```

Os testes de integração usam repositórios temporários, com Git local.

## Reprodução dos experimentos

O primeiro comando baixa os commits fixados de Brazilian Utils, BrasilAPI e `rows`, confere as posições por arquivo e grava os CSVs. Instale as dependências para refazer os gráficos e o PDF. [Manifesto do corpus](experimentos/corpus.json)

```sh
python -m experimentos.benchmark
python -m pip install -r experimentos/requirements.txt
python -m experimentos.plot
python -m experimentos.report
```

- [Relatório](output/pdf/relatorio-tecnico.pdf)
- [Corpus por repositório](output/experimentos/corpus.csv) e [contagens por consulta](output/experimentos/comparacoes.csv)
- Gráficos por [tamanho do corpus](output/experimentos/curva_N.png) e [comprimento do padrão](output/experimentos/curva_m.png)
