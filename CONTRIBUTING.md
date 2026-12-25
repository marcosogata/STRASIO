# Como colaborar com o STRASIO

## Fluxo de trabalho

1. Toda mudança começa por uma *issue* que diz o que será feito.
2. O código é escrito em uma *branch*, junto com os testes.
3. Um *pull request* leva a mudança para a `main`, com um resumo em português.
4. A mudança só entra depois da revisão e com todos os testes passando.

## Idiomas

- **Inglês:** código, nomes de variáveis e comentários.
- **Português:** *issues*, *pull requests*, documentos técnicos e textos da interface.

## Unidades

Todo o cálculo usa **N, mm e MPa**, que são as unidades das fórmulas de ligações da NBR 7190-1. A conversão para kN, m e cm acontece só na entrada e na saída.

## Fórmulas de norma

- Cada verificação é uma **função pura**: recebe números, devolve números e não altera nada.
- O comentário da função cita a norma, o item e a tabela. Exemplo: `NBR 7190-1:2022, 6.5.5`.
- A numeração das tabelas da NBR 7190-1 está deslocada no texto a partir da 15. Cite sempre o número que aparece no **título** da tabela.
- Quando a norma deixa dúvida, siga o arquivo de [interpretações](docs/nbr7190/interpretacoes.md) e cite o código, como `INT-01`. Dúvida nova vira *issue*: não decida sozinho no código.

## Testes

- Nenhuma fórmula entra sem um teste com resultado conhecido, vindo de conta à mão, de bibliografia ou de outro programa.
- Os exemplos ficam em [docs/validacao](docs/validacao/v0.1.md), com a conta explicada, e em `tests/validation`, com os números que os testes leem.
- O resultado esperado nunca é copiado do próprio STRASIO.

## Direitos autorais das normas

As normas da ABNT são protegidas. Não envie PDFs, imagens nem trechos transcritos. Citar números de itens e tabelas e programar as fórmulas é permitido no projeto.
