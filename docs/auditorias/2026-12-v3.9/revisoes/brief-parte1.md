Pacote: <auditoria>/alvo/repo (somente leitura; NÃO altere). Commit a54b666. Para testar, copie para uma pasta nova em /tmp.
É um pacote Python/Markdown que instala agentes, hooks e um portão de commit no Claude Code.
Responda, só a partir do código (não dos .md), com arquivo:linha:
1. Em que condições exatas `portao_commit.py` exige revisões? Em quais commits ele não exige?
2. Como é calculada a impressão digital do código e em que momento ela é gravada para uma revisão?
3. Quais arquivos ficam fora dessa impressão digital?
4. Como uma "violação de cargo" é atribuída e quando ela deixa de ser registrada?
5. O que o contrato do revisor verifica de fato, e o que ele apenas acredita?
6. O que `evals/rodar_eval.py` mede? O que pode fazê-lo errar?
7. O que `fluxo.py proximo` sabe e não sabe sobre aprovação humana?
8. Quais comandos (global/skills) terminam em commit sem criar o PRD que o portão usa?
