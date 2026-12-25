# Interpretações da NBR 7190-1:2022

Trechos da norma que estão incompletos, vagos ou em conflito, e como o STRASIO os trata. O código cita o identificador (`INT-01` etc.), e a memória de cálculo informa quando uma interpretação foi usada.

## Aprovadas

| Código | Item | Dúvida | Decisão |
| --- | --- | --- | --- |
| INT-01 | 6.3.3 e Tabela 3 | A compressão perpendicular às fibras tem dois valores: 0,25 · f_c0,d · α_n e o da tabela | Usar o menor |
| INT-02 | 6.4.2, Tabelas 2 e 3 | O cisalhamento tem valor na tabela e uma expressão a partir de f_c0,d | Usar a tabela; a expressão só quando faltar o valor |
| INT-03 | 6.7.4.9 e 5.8.4 | A MLC tem k_mod3, ausente da fórmula geral | Multiplicar k_mod1, k_mod2 e k_mod3 na MLC |
| INT-04 | 7.1.12, Tabela 17 | A rigidez do anel metálico usa divisor 80, muito diferente do Eurocode 5 | Seguir a norma e avisar na memória de cálculo |
| INT-05 | 7.2 b) | O limite do diâmetro do prego com pré-furação está redigido como "maior que" 1/4 da espessura | Ler como até 1/4 |
| INT-06 | 6.8.2 | Falta impressa a condição da altura L2 dos espaçadores | Buscar na NBR 7190:1997 |
| INT-07 | 11.2.5, Tabela 24 | Falta a correção da taxa de carbonização dos painéis | Buscar na EN 1995-1-2 |
| INT-08 | 8.2, Tabela 21 | Os limites de flecha são faixas | Adotar o mais rígido como padrão, editável |
| INT-09 | 5.8.4.1 | Não há classe de duração definida para a sobrecarga de cobertura | Longa duração como padrão, editável |
| INT-10 | 7.2 | O efeito de confinamento só é recomendado após ensaio | Desligado por padrão |
| INT-11 | 6.2.4 e 6.3.3 | O α_n, que aumenta a resistência em áreas pequenas de apoio, também multiplica o valor da Tabela 3? | Não multiplicar (exemplo 7) |
| INT-12 | 6.4.3 e 6.4.4 | Em viga entalhada perto do apoio, dá para usar a cortante reduzida? | Usar a cortante total no entalhe (exemplo 9) |
| INT-13 | 6.2.3 e Tabela 3 | A tração perpendicular às fibras tem dois valores: 0,06 · f_t0,d e o da tabela. Na C24, o primeiro é cerca de duas vezes o segundo | Usar o menor, como na INT-01 |
| INT-14 | 6.3.4 a 6.3.7 e 6.2.8 | Na flexão com fibras inclinadas, a norma manda reduzir f_m,d, mas não diz qual resistência perpendicular usar | Usar a de tração, que é a menor |
| INT-15 | 6.5.6 | A verificação de estabilidade lateral não cobre a flexão em torno do eixo fraco, como em uma tábua deitada (h < b) | Dispensar, porque a viga não tomba nesse caso |
| INT-16 | 6.4.3 | A distância z da redução da cortante vai do apoio até a carga ou até a seção verificada? | Até cada carga, que é a leitura mais segura |
| INT-17 | 6.5.5 e 6.5.2 | A curvatura inicial da barra aparece entre as causas de momento. A curvatura tolerada, de até L/300, precisa entrar como momento extra? | Não, porque o coeficiente β_c já a considera (exemplo 11). Ver a nota abaixo |
| INT-18 | 8.2, Tabela 21 | A tabela dá limites de flecha para vigas biapoiadas ou contínuas e para balanços, mas não para vigas de um vão com engaste | Usar os das vigas contínuas quando um dos lados, ou os dois, são engastados |
| INT-19 | 6.5.6 | A verificação exige que as duas extremidades da viga não girem em torno do eixo longitudinal. E a ponta livre de um balanço? | O usuário informa se a ponta livre está travada. Se não estiver, a estabilidade lateral aparece como não verificada |

Aprovadas em 25/12/2026. As INT-11 e INT-12 surgiram ao resolver os [exemplos de validação](../validacao/v0.1.md), as INT-13 a INT-17, ao programar a v0.1, e as INT-18 e INT-19, ao programar os vínculos da viga na v0.2.

## Nota sobre a INT-17

- **Não soma:** a curvatura acidental de até L/300 na madeira serrada ou roliça.
- **Soma sempre:** os momentos de excentricidade conhecida da carga, de força lateral, de curvatura de projeto e de deformações impostas.
- **Curvatura acima de L/300:** a peça está fora do item 6.5.2, e o β_c da norma não vale para ela.

O β_c = 0,2 equivale a uma flecha inicial menor que a tolerância. Em pilares C24 de 150 × 150 mm, com 1,5 a 6 m e flecha de L/300, o cálculo de 2ª ordem dá uma resistência cerca de 5% menor que a da norma, com a interação quadrática de 6.3.7, e de 5% a 15% menor, com a interação linear. A conta usa resistências características e E_0,05, como o λ_rel da norma.
