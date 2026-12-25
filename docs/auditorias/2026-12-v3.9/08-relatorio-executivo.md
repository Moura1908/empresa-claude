# Auditoria da Empresa Claude — relatório executivo

24/12/2026 · commit `a54b666` (v3.9.0) · nada foi alterado no seu repositório

## Em uma frase
O desenho é bom e autoral, mas **o portão de commit tem furos em uso comum**, a régua que mede os revisores **errou justamente na última decisão**, e ainda **não há prova de que a empresa ajude mais do que o Claude Code sozinho**.

## Camada 1 — Respostas diretas

**1. O que é hoje?** Um sistema de controle para o Claude Code: 13 cargos, hooks que impõem quem escreve onde, e um portão que só deveria aceitar código revisado. É mais "governança de agentes" do que "time que produz mais".

**2. Maturidade?** Mecanismos: funcional, acima da média para um projeto pessoal. Avaliação de resultado: inicial.

**3. Serve para uso diário?** Sim, no `--enxuto` e com sandbox ativo, **depois da onda 0**. Hoje, um arquivo chamado `página.tsx` pode mudar depois de aprovado sem ninguém notar. A main também não é a versão que você vinha usando: desde novembro você passou para a branch do Codex, que tem os mesmos defeitos.

**4. Maiores diferenciais?**
- Aprovação amarrada à impressão digital do código, e não à palavra do modelo.
- Próxima etapa calculada por evidência, então dá para retomar.
- Limitações escritas com honestidade.

**5. Maiores problemas?**

| Problema | Prova |
|---|---|
| Nome com acento engana a revisão, o scanner e até a branch (`feat/cobrança`) | reproduzido |
| `git -c user.name="Heitor Moura" commit` pula o portão inteiro | reproduzido no Claude Code real |
| Código mudado durante a revisão sai como "igual ao revisado" | reproduzido no Claude Code real |
| O portão olha o disco, mas o commit leva o índice do git | reproduzido |
| `verificar.sh` diz "tudo certo" sem verificar nada | reproduzido |
| Fora de `feat/` ou `fix/` com PRD, nenhuma revisão é exigida, e ninguém avisa | reproduzido |

**6. Onde desperdiça?** Nas 86 skills de terceiros: ~5,5 mil tokens estimados em toda sessão e todo subagente, em qualquer projeto. E em manter duas branches.

**7. O que está complexo demais?** Os filtros de texto do terminal. O sandbox já faz o trabalho; pare de ampliá-los.

**8. O que está superficial?** O avaliador (palavra-chave, um cenário) e a medição de 11 dos 13 cargos (nenhuma).

**9. Preservar?** `fluxo.py`, contrato dos revisores, política por cargo, validador de skills, BASELINE, `MELHORIAS.md` e a suíte.

**10. Remover?** Nenhum agente por enquanto. Sai a instalação automática das 86 skills, a `security-review` desatualizada e o `.impeccable/`.

**11. Primeiro?** O portão (onda 0, 2 a 3 dias).

**12. Potencial de portfólio?** Alto, se a história for "revisão verificável" e não "13 agentes". Falta uma demo de 30 segundos, um release e um número.

**13. Genuinamente autoral?** Instalador, hooks, fluxo por evidência, avaliador e testes. As skills de terceiros têm crédito. Não busquei se alguém já fez algo igual.

**14. O que falta provar?** Se ajuda; se os outros 11 cargos funcionam; um `/feature` completo até o commit; o sandbox na **sua** máquina.

**15. Próximo passo de maior retorno?** T-01, T-02 e T-03 de `07-tarefas.md`. Uma ideia resolve três furos: conferir a revisão num `pre-commit` do próprio git. Testei: pegou 5 de 5 formas de commit e não atrapalhou o do dono.

## Três notícias boas que você não tinha
1. **O sandbox funciona.** O `AUDITORIA.md` dizia "não medido". Com ele, a credencial-isca e o `.env` ficaram ilegíveis e os hooks, intocáveis. Sem ele, tudo vazou. Vale resolver o AppArmor da sua máquina; a documentação oficial agora traz o perfil.
2. **Dá para registrar a sua aprovação.** O projeto dizia que a plataforma não garantia isso. Na versão 2.1.358 o hook recebe a pergunta e a resposta.
3. **Dá para testar no Claude Code real sem gastar crédito**, com um modelo falso local. Foi assim que confirmei os furos do portão em condição real.

## O erro na régua (v3.9.0)
As skills entraram no `appsec-reviewer` porque, sem elas, ele teria deixado passar a falta de rate limit. **Ele não deixou.** O relatório dele tem "Sem limite de requisições", com arquivo e linha; o avaliador só não conhecia essa frase. Isso não prova que a decisão foi errada: prova que ela ficou sem evidência.

## Camada 2 — Maturidade

Rubrica: 0–2 ausente · 3–4 inicial com lacunas · 5–6 funcional em condições limitadas · 7–8 consistente com evidência · 9–10 elevada e reproduzível. Sem nota geral: as dimensões não se somam.

| Dimensão | Nota | Por quê |
|---|---|---|
| Arquitetura | 7 | estado por evidência; portão no lugar errado |
| Qualidade de código | 7 | funções pequenas; três pontos complexos |
| Engenharia multiagente | 6 | papéis impostos; 2 de 13 medidos |
| Orquestração | 6 | determinística e retomável; aprovação não registrada |
| Segurança defensiva | 6 | sandbox comprovado; furos silenciosos no portão |
| Confiabilidade | 5 | falha fechada, mas aprova o que não devia em uso comum |
| Gestão de contexto | 4 | contexto fixo quase dobra (~12,9 → ~24,3 mil tokens) sem ganho medido |
| Memória | 5 | filtra a entrada; validade depende do modelo |
| Avaliações | 4 | existe, com gabarito prévio; régua falha e cenário saturado |
| Testes | 8 | 163 de 165 em máquina nova; 9 de 12 mutantes mortos |
| Eficiência | SEM EVIDÊNCIA SUFICIENTE | nenhum `/feature` completo medido |
| Observabilidade | 4 | conta delegações e reprovações; sem custo por feature |
| Experiência de uso | 5 | instala em 35 s; 15 avisos e bloqueios sem risco |
| Manutenibilidade | 6 | testes ajudam; duas branches pesam |
| Originalidade | 7 | combinação própria; anterioridade não pesquisada |
| Documentação | 7 | honesta e testada; algumas promessas sem a condição |
| Maturidade open-source | 4 | sem tag, release, CONTRIBUTING nem SECURITY |
| Valor de portfólio | 7 | profundidade real; falta demonstração |

O seu `AUDITORIA.md` dava 8 em segurança e 9 em testes e documentação. Minhas notas são menores porque testei o que ele não testou, não porque piorou.

## Questionando suas premissas
- **"Mais processo dá mais qualidade."** Um teste externo com 50 tickets viu ganho em tarefa grande e **nenhum** em bug ou mudança de 1 a 2 arquivos. É de uma empresa que vende serviço, com ruído alto, mas aponta para o `--enxuto` como padrão.
- **"Mais conhecimento ajuda."** Um estudo de 2026 não achou melhora com arquivos de contexto e viu custo mais de 20% maior. O próprio ECC empatou com "nenhum harness" no seu primeiro benchmark.
- **"13 agentes impressionam."** Para quem contrata, um portão que funciona e um número honesto impressionam mais.

## Limites desta auditoria
- Não rodei nenhum modelo de verdade: sei o que os **mecanismos** fazem, não o quanto os **agentes** acertam.
- Não testei sua máquina, macOS, agent teams nem a branch do Codex a fundo.
- O revisor independente é outra instância de IA, não uma pessoa.
- Os 12 casos do avaliador foram feitos para estressar; não são taxa de erro.

## Onde está o resto

| Quero… | Arquivo |
|---|---|
| continuar em outra sessão | `00-estado.md` |
| entender o sistema | `01-mapa-do-sistema.md` |
| ver problemas e provas | `02-descobertas.md` |
| agente por agente | `03-agentes-e-skills.md` |
| avaliador e benchmark | `04-avaliacoes-e-benchmark.md` |
| ECC, referências, autoria | `05-referencias-e-autoria.md` |
| propostas, rejeitadas, roadmap | `06-propostas-e-roadmap.md` |
| tarefas para uma IA executar | `07-tarefas.md` |
