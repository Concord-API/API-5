# Ratio
> (do latim: razão, fundamento). De *ratio decidendi* — o fundamento determinante de uma
> decisão judicial, o que de fato se repete e se torna padrão.

Veja a versão em inglês da documentação [aqui](../../README.md)

![home](../../Assets/home.jpeg)

## Sumário
- [Introdução](#introdução)
- [Principais funcionalidades](#principais-funcionalidades)
- [Product Backlog](#product-backlog)
  - [Disitribuição por Sprint](#distribuição-por-sprint)
  - [MoSCoW](#moscow)
  - [Escala de Estimativa](#escala-de-estimativa)
  - [Fora de escopo](#fora-de-escopo)
- [Critérios de Aceitação](../pt_br/Scrum/acceptance-criteria.md)
- [DoD](../pt_br/Scrum/definition-of-done.md)
- [DoR](../pt_br/Scrum/definition-of-ready.md)
- [Modelo de tasks](../pt_br/Scrum/task-model.md)
- [Meta do produto](../pt_br/Scrum/product-goal.md)
- [Requisitos Funcionais](../pt_br/functional-requirements.md)
- [Requisitos Não Funcionais](../pt_br/non-functional-requirements.md)
- [DevOps](../pt_br/DevOps/README.md)
- [Time](#time)
- [Como contribuir](#como-contribuir)
  - [Branches](#branches)
  - [Commits](#commits)
- [Modelo Dimensional](../dimensional-model.svg)

## Introdução
O Ratio se propõe a eliminar o trabalho manual e fragmentado de análise de jurisprudência que impede advogados e juízes de identificar com segurança onde os tribunais se posicionam sobre uma tese — permitindo avaliar rapidamente sua aceitação, recorrência e grau de consolidação para fundamentar decisões e estratégias jurídicas. Para isso, centraliza e analisa jurisprudência, precedentes e doutrina do TJSP, TJRJ, TJMG, STJ e STF em um Data Warehouse jurídico, com busca semântica por tema e geração de indicadores e padrões decisórios rastreáveis até suas fontes originais.

## Principais funcionalidades
- **Busca de temas em linguagem natural** — o usuário descreve o caso com as próprias palavras e recebe o tema jurídico já identificado, sem precisar montar sintaxe de busca nem saber o nome técnico da tese.
- **Padrão decisório consolidado** — taxa de acolhimento, volume de processos e tribunais envolvidos, calculados automaticamente. Elimina a tabulação manual de decisões em planilha.
- **Score de força do entendimento** — mostra o quanto aquele padrão está consolidado (ou instável), ponderando concordância entre as decisões, volume, cobertura e atualidade.
- **Rastreabilidade** — todo número exibido leva de volta à sua fonte e data de extração; nenhuma métrica é inventada ou calculada no escuro.
- **Cobertura multitribunal** — dados centralizados de TJSP, TJRJ e TJMG — os três tribunais estaduais com maior volume processual do país — mais os dois tribunais superiores, STJ e STF.
- **Acesso à jurisprudência e à doutrina relacionadas** — para manter tudo rastreável, os dados de todo processo por trás de um tema são exibidos dentro do produto, extraídos do site do próprio tribunal, e os julgados, os precedentes qualificados e a doutrina relacionados a ele continuam acessíveis.

# Product Backlog

| ID | Prioridade | Sprint | Descrição | Estimativa |
| --- | --- | --- | --- | --- |
| [**US-01**](../pt_br/Scrum/acceptance-criteria.md#us-01--busca-de-tema-em-linguagem-natural) | Must | 1 | Como **usuário**, quero digitar o tema do meu caso em linguagem natural e receber temas jurídicos curados — não uma lista de processos — para descobrir como ele vem sendo decidido sem garimpar um acórdão por vez | 8 |
| [**US-02**](../pt_br/Scrum/acceptance-criteria.md#us-02--resultados-ordenados-pela-força-do-entendimento) | Must | 1 | Como **usuário**, quero os resultados ordenados por quão consolidado está o entendimento, e não por relevância de texto, para encontrar primeiro o que sustenta minha tese | 2 |
| [**US-09**](../pt_br/Scrum/acceptance-criteria.md#us-09--ler-o-entendimento-em-prosa) | Must | 1 | Como **usuário**, quero ler o entendimento do tema em prosa, abrindo com o número que responde à pergunta e com a contagem de casos ao lado de cada percentual, para entender o padrão sem abrir uma tabela | 8 |
| [**US-10**](../pt_br/Scrum/acceptance-criteria.md#us-10--ver-a-distribuição-dos-resultados-em-uma-figura) | Must | 1 | Como **usuário**, quero ver a distribuição de resultados do tema em uma figura com a fonte declarada, para ver de relance quanto é procedente, parcialmente procedente e improcedente | 5 |
| [**US-21**](../pt_br/Scrum/acceptance-criteria.md#us-21--saber-o-que-citar-além-da-jurisprudência) | Must | 1 | Como **usuário**, quero ver a doutrina relacionada ao tema, com autor, obra e link para o artigo quando houver, para saber o que citar além da jurisprudência | 8 |
| [**US-24**](../pt_br/Scrum/acceptance-criteria.md#us-24--conhecer-o-escopo-de-cobertura) | Must | 1 | Como **usuário**, quero que toda tela deixe claro que os dados cobrem TJSP, TJRJ, TJMG, STJ e STF, para não tirar uma conclusão nacional de um percentual que reflete apenas esses cinco tribunais | 2 |
| [**US-25**](../pt_br/Scrum/acceptance-criteria.md#us-25--conhecer-a-fonte-e-a-data-de-todo-número) | Must | 1 | Como **usuário**, quero saber a fonte e a data de extração de todo número que estou vendo, para saber exatamente o que estou citando | 3 |
| [**US-26**](../pt_br/Scrum/acceptance-criteria.md#us-26--ver-sem-dado-explicado-em-vez-de-um-campo-vazio) | Must | 1 | Como **usuário**, quero que a tela me diga o que não existe e por quê, em vez de mostrar um campo vazio ou um valor plausível, para não construir uma peça sobre dado que não existe | 3 |
| [**US-03**](../pt_br/Scrum/acceptance-criteria.md#us-03--comparar-teses-na-lista-de-resultados) | Must | 2 | Como **usuário**, quero ver em cada resultado o score, a área do direito, o título da tese, um resumo curto, os tribunais, o volume, o período, a última decisão e o percentual favorável, para comparar teses antes de abrir qualquer uma delas | 8 |
| [**US-04**](../pt_br/Scrum/acceptance-criteria.md#us-04--filtrar-os-resultados-para-o-formato-do-meu-caso) | Must | 2 | Como **usuário**, quero filtrar os resultados por tribunal, período, instância e força mínima, vendo quantos processos cada tribunal tem, para restringir a lista ao meu caso | 5 |
| [**US-06**](../pt_br/Scrum/acceptance-criteria.md#us-06--o-score-de-0-a-100) | Must | 2 | Como **usuário**, quero um score de 0 a 100 dizendo o quanto o entendimento sobre o tema está consolidado, para saber se a tese vale ser defendida ou é uma briga aberta | 8 |
| [**US-07**](../pt_br/Scrum/acceptance-criteria.md#us-07--o-grau-em-linguagem-jurídica) | Must | 2 | Como **usuário**, quero que o score venha com uma classificação em linguagem que já existe no meio jurídico — Consolidada, Dominante, Em formação, Divergente — para não ter de interpretar uma escala inventada | 2 |
| [**US-11**](../pt_br/Scrum/acceptance-criteria.md#us-11--ver-o-alinhamento-evoluir-ao-longo-do-tempo) | Must | 2 | Como **usuário**, quero ver como o alinhamento do tema evoluiu ano a ano, com a frase de tendência, para saber se o entendimento está se firmando ou mudando | 5 |
| [**US-12**](../pt_br/Scrum/acceptance-criteria.md#us-12--ver-o-alinhamento-por-tribunal) | Must | 2 | Como **usuário**, quero ver o alinhamento do tema por tribunal, para saber se a tese se sustenta igual em São Paulo, Rio de Janeiro, Minas Gerais e nos tribunais superiores (STJ e STF) | 3 |
| [**US-14**](../pt_br/Scrum/acceptance-criteria.md#us-14--comparar-o-comportamento-de-cada-tribunal) | Must | 2 | Como **usuário**, quero uma tabela do comportamento de cada tribunal — decisões, alinhamento e data da mais recente — para comparar o meu tribunal com os outros | 3 |
| [**US-15**](../pt_br/Scrum/acceptance-criteria.md#us-15--conferir-a-amostra-de-processos-por-trás-do-tema) | Must | 2 | Como **usuário**, quero uma amostra auditável dos processos por trás do tema, com câmara, data e resultado, para conferir os casos antes de citá-los | 5 |
| [**US-17**](../pt_br/Scrum/acceptance-criteria.md#us-17--saber-se-as-câmaras-do-tribunal-divergem) | Should | 2 | Como **usuário**, quero saber se as câmaras do meu tribunal estão decidindo igual, para identificar divergência interna antes de decidir | 5 |
| [**US-27**](../pt_br/Scrum/acceptance-criteria.md#us-27--exportar-as-decisões-do-tema) | Should | 3 | Como **usuário**, quero exportar para CSV as decisões que sustentam o tema, para trabalhar os dados fora da ferramenta | 5 |
| [**US-28**](../pt_br/Scrum/acceptance-criteria.md#us-28--copiar-a-citação-pronta-para-colar) | Should | 3 | Como **usuário**, quero copiar a citação do tema já com a fonte, a data de extração, o escopo e o `n`, para colar sem redigitar | 3 |
| [**US-39**](../pt_br/Scrum/acceptance-criteria.md#us-39--ver-os-dados-do-processo-dentro-do-ratio) | Should | 3 | Como **usuário**, quero ver os dados de cada processo da amostra dentro do Ratio, extraídos do site do próprio tribunal, para conferir o processo sem sair do produto | 5 |
| [**US-40**](../pt_br/Scrum/acceptance-criteria.md#us-40--ver-os-julgados-por-trás-do-tema) | Should | 3 | Como **usuário**, quero ver os julgados que compõem a jurisprudência do tema, com tribunal, órgão julgador, data, ementa e link para a página do tribunal, no mesmo padrão de tabela dos processos, para ler como os tribunais decidiram e não apenas contar os casos | 8 |
| [**US-41**](../pt_br/Scrum/acceptance-criteria.md#us-41--ver-os-precedentes-qualificados-relacionados-ao-tema) | Should | 3 | Como **usuário**, quero ver os precedentes qualificados relacionados ao tema — súmulas, temas repetitivos, IRDR, IAC e repercussão geral —, com tipo, número, tribunal, tese e situação, para saber o que vincula os tribunais neste tema e não apenas como eles têm decidido | 8 |
| [**US-42**](../pt_br/Scrum/acceptance-criteria.md#us-42--ver-quais-temas-mudaram) | Should | 4 | Como **usuário**, quero ver quais temas mudaram nos últimos dois anos, com a taxa e a contagem de processos de cada período, para saber quais entendimentos estão virando antes de me apoiar em decisões mais antigas | 8 |
| [**US-43**](../pt_br/Scrum/acceptance-criteria.md#us-43--ver-o-tema-antes-e-depois-da-tese-vinculante) | Should | 4 | Como **usuário**, quero ver no gráfico anual do tema a data em que o STJ julgou o tema repetitivo relacionado, e como os processos do tema foram decididos antes e depois dela, para saber se os tribunais mudaram de rumo depois da tese vinculante | 8 |
| **US-13** | Could | 3 | Como **usuário**, quero que a aba que estou vendo seja refletida na URL, para enviar a um colega o link exato da parte que quero mostrar | 5 |

## Distribuição por sprint

| Sprint | Janela | Histórias | Pontos |
| --- | --- | --- | --- |
| **Sprint 1** | 07/09 – 27/09 | 8 | 39 |
| **Sprint 2** | 05/10 – 25/10 | 9 | 44 |
| **Sprint 3** | 02/11 – 22/11 | 6 | 34 |
| **Sprint 4** (extra) | 23/11 – 11/12 | 2 | 16 |

A Sprint 4 é uma sprint extra, fora da janela de entrega planejada. Ela traz duas histórias que melhoram o produto para a Feira de Soluções em 03/12 e passam o DevOps implementado nas últimas sprints por todo o processo de desenvolvimento, e termina em 11/12.

## MoSCoW

| Prioridade | Significado |
| --- | --- |
| **Must** | Obrigatório para a entrega. Sem ele o produto não atende ao seu objetivo principal e não é avaliável. Priorizado à frente de tudo. |
| **Should** | Importante para uma entrega completa. O produto ainda funciona sem ele, mas sua ausência é perda real de qualidade, usabilidade ou cobertura. Entra se sobrar capacidade depois dos Must. |
| **Could** | Melhoria desejável. Agrega valor, mas não compromete a entrega se ficar de fora. Primeiro grupo a ser cortado quando tempo ou capacidade aperta. |
| **Won't** | Fora desta entrega. Analisado e deliberadamente não construído neste ciclo — registrado em *Fora de escopo* para não voltar como surpresa. |

## Escala de estimativa

| SP | Significado | Camadas | Incerteza |
| --- | --- | --- | --- |
| **1** | ajuste isolado: um texto, uma formatação | 1 | nenhuma |
| **2** | a última peça de algo que outra história já entregou | 1 | nenhuma |
| **3** | trabalho autocontido em uma camada: um bloco, uma tabela, um componente | 1 | nenhuma |
| **5** | duas camadas, ou uma regra que alguém precisa definir | 2 | alguma |
| **8** | vai do banco até a tela, ou o time nunca fez | 3+ | real |
| **13** | grande **e** incerta — topo da escala, candidata a ser quebrada no refinamento | todas | alta |

## Fora de escopo

Analisado e deliberadamente não construído neste ciclo.

| Item | Por quê |
| --- | --- |
| **Matéria criminal** | O produto atende só ao ramo cível. Processos criminais não são carregados, não aparecem na busca e o chatbot não os responde. O sentido de um resultado se inverte no penal (*procedência* é condenação), e isso faria um percentual "favorável" ser lido ao contrário. |
| **Aviso de dado desatualizado** (antiga US-29) | Removido do backlog. A data de extração já é exibida em toda tela com números (US-25), então um aviso separado, com limite de defasagem, não acrescenta nada. |

## Time
<div align="center">
<table>
<thead>
<tr>
<th align="center">Integrante</th>
<th align="center">Função</th>
<th align="center">GitHub</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center">Vinicius de Pádua</td>
<td align="center">Product Owner</td>
<td align="center"><a href="https://github.com/orgs/vp-p"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
</tr>
<tr>
<td align="center">João Vitor Andrade</td>
<td align="center">Scrum Master</td>
<td align="center"><a href="https://github.com/joaoandrade17"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
</tr>
<tr>
<td align="center">João Vitor Baranov</td>
<td align="center">Desenvolvedor</td>
<td align="center"><a href="https://github.com/JoaoBaranov"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
</tr>
<tr>
<td align="center">Victor Nogueira</td>
<td align="center">Desenvolvedor</td>
<td align="center"><a href="https://github.com/victorgsnogueira"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
</tr>
<tr>
<td align="center">Richard Cordeiro</td>
<td align="center">Desenvolvedor</td>
<td align="center"><a href="https://github.com/RichardCordeiro"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
</tr>
<tr>
<td align="center">Isaac Oliveira</td>
<td align="center">Desenvolvedor</td>
<td align="center"><a href="https://github.com/IsaacOliveiraSouza"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
</tr>
<tr>
<td align="center">Thiago Abreu</td>
<td align="center">Desenvolvedor</td>
<td align="center"><a href="https://github.com/thiagosabreu"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
</tr>
</tbody>
</table>
</div>

## Como contribuir
### Branches
- **Feature branching + uma branch por user story**
- **main:** branch principal e estável do projeto. Recebe merge a cada user story concluída, após revisão e aprovação.
- **usX** (ex.: `us1`, `us9`, `us21`): cada user story tem sua própria branch base, com o número da US sem zero à esquerda, onde se integram todas as tasks daquela história.
- **us0:** a branch base do **Technical Foundation** — as tasks `0.Y` (schema, pipeline, esqueleto do frontend), que não pertencem a nenhuma user story.
- **id-da-task-nome-da-task-com-hifens-no-lugar-dos-espacos:** cada task tem sua própria branch, criada a partir da branch da user story a que pertence e mergeada de volta nela. O nome é o ID da task seguido do título dela no board, sem referência à user story — o ID já diz a que história ela pertence (`1.1` é da US-01, `0.12` do Technical Foundation). Sem acento, crase, aspas ou barra. Exemplo: `0.12-Create-the-dw-schema-migration-and-apply-it-on-API-startup`
- **Proteção:** ninguém dá push direto na `main` nem numa branch `usX`. Toda mudança entra por pull request, a partir de uma branch de task.
- **Repositório de documentação:** como as branches deste repositório não estão vinculadas a tarefas, seguem um padrão diferente. Levam o nome da aplicação, a palavra "**DOCS**" e uma descrição do que está sendo feito — por exemplo, `RATIO-DOCS-Definition-of-Done`, `RATIO-DOCS-Product-Backlog`
### Commits
**Todo commit em qualquer repositório deste projeto deve ser escrito em inglês.**
Cada commit deve ser pequeno, descritivo e direto, seguindo a convenção semântica:

- `feat:` descrição da nova funcionalidade
- `fix:` correção de bug ou comportamento inesperado
- `refactor:` melhoria de código sem mudança de comportamento
- `docs:` atualização de documentação
- `test:` adição ou alteração de testes do projeto — unidade, integração, contrato, ponta a ponta
- `chore:` configuração, build ou manutenção

O commit leva **só a linha do assunto**, sem corpo descritivo.

Exemplo: `feat: add semantic search by legal topic`

### Releases
Todo pull request para a `main` leva **exatamente um** label `release:*`. É ele que decide a versão `vX.Y.Z` publicada no merge. A release é criada automaticamente depois que o CI da `main` passa.

| Label | Quando usar | Efeito na versão | Exemplo |
|---|---|---|---|
| `release:sprint` | último PR para a `main` da sprint (a entrega da sprint) | sobe o **X** e zera Y e Z | `v1.2.1` → `v2.0.0` |
| `release:us` | user story concluída (PR `usX` → `main`) | sobe o **Y** e zera o Z | `v1.2.1` → `v1.3.0` |
| `release:fix` | correção que vai direto para a `main` | sobe o **Z** | `v1.2.1` → `v1.2.2` |
| `release:none` | mudança sem efeito para o cliente (CI, documentação) | não publica release | — |

- **X** conta as sprints entregues, **Y** as user stories entregues desde a última sprint e **Z** as correções desde a última user story.
- A versão sobe de sprint **no fim** dela: o `release:sprint` vai no último PR da sprint para a `main`. Se no fim não sobrar PR de user story, abre-se um PR só da entrega com esse label.
- Task não gera versão, porque o PR dela vai para a `usX`, não para a `main`. Correção dentro de uma user story em andamento também não: ela entra na própria `usX`.
- Antes da primeira entrega, as versões ficam em `0.Y.Z`. A primeira sprint entregue gera a `v1.0.0`.
- Cada repositório tem a própria numeração: a `v1.2.0` do backend não corresponde à `v1.2.0` do frontend.

Exemplo de uma sprint:

| Evento | Label | Versão |
|---|---|---|
| US-01 concluída | `release:us` | `v0.1.0` |
| correção na `main` | `release:fix` | `v0.1.1` |
| US-02 concluída | `release:us` | `v0.2.0` |
| última US da sprint 1 | `release:sprint` | `v1.0.0` |
| primeira US da sprint 2 | `release:us` | `v1.1.0` |