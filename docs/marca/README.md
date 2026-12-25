# Identidade visual do STRASIO

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="svg/strasio-vertical-negativo.svg">
  <img src="svg/strasio-vertical.svg" alt="STRASIO, Structural Analysis Suite and Optimization" width="360">
</picture>

## Significado

O símbolo do STRASIO representa a transformação progressiva de um domínio geométrico em uma solução matemática.

- **Largura constante:** cada contorno tem a mesma largura em qualquer direção. Representa regularidade e equilíbrio.
- **Continuidade tangencial:** os arcos se unem com a mesma tangente, sem quina.
- **Redução progressiva do domínio:** o lado do triângulo gerador vai de 8 a 4 e chega a 0, uma abstração do processo de otimização.
- **Núcleo circular:** é o limite exato da família quando o lado chega a zero. Representa a solução.
- **Rotação intermediária:** o segundo nível gira 15° em torno do mesmo centro, uma transformação geométrica controlada.

## Construção geométrica

Cada contorno é formado por seis arcos com centro nos vértices de um triângulo equilátero: três de raio *r*, nos cantos, e três de raio *s + r*, nos lados. Os triângulos têm o mesmo centro. Quando o lado chega a zero, os arcos formam um círculo.

![Construção do símbolo em quatro passos](construcao.png)

| Contorno | Lado do triângulo, *s* | Raio do canto, *r* | Raio do lado, *s + r* | Largura, *s + 2r* | Giro |
|---|---|---|---|---|---|
| Externo | 8 | 3 | 11 | 14 | 0° |
| Intermediário | 4 | 3 | 7 | 10 | 15° (horário) |
| Núcleo (círculo) | 0 | 3 | 3 | 6 | não se aplica |

As medidas estão em módulos. Um módulo vale 1/14 da largura do símbolo.

## Cores

| Uso | Externo | Intermediário | Núcleo | Nome |
|---|---|---|---|---|
| Fundo claro | `#143A5C` | `#3C7DB4` | `#B9DAF0` | `#143A5C` |
| Fundo escuro | `#3C7DB4` | `#86B9DF` | `#D8EBF8` | `#FFFFFF` |

## Arquivos

Cada versão existe em SVG, na pasta [`svg`](svg), e em PNG com fundo transparente, na pasta [`png`](png).

| Arquivo | Conteúdo |
|---|---|
| `strasio-vertical` | Símbolo, nome e assinatura |
| `strasio-horizontal` | Símbolo e nome |
| `strasio-simbolo` | Só o símbolo |

| Final do nome | Quando usar |
|---|---|
| sem sufixo | Fundo claro |
| `-negativo` | Fundo escuro |
| `-uma-cor` | Impressão em uma cor, fundo claro |
| `-uma-cor-branco` | Impressão em uma cor, fundo escuro |

O ícone do programa está na pasta [`icone`](icone): o logo colorido sobre um quadrado branco, igual em todos os tamanhos. O arquivo `strasio.ico` reúne os tamanhos de 16 a 256 px para o Windows.

## Regras de uso

- Deixe 3 módulos livres em volta da marca.
- Largura mínima: vertical com assinatura, 60 mm ou 350 px; horizontal, 32 mm ou 128 px; símbolo, 5 mm ou 16 px.
- Não mude a proporção 14:10:6 nem o giro de 15°.
- Não gire nem deforme o símbolo inteiro.
- Não troque as cores entre os níveis.
- Não redesenhe os contornos à mão: use os arquivos SVG.
