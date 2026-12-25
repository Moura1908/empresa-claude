Tente DERRUBAR cada afirmação. Para cada uma: CONFIRMADA / PARCIAL / REFUTADA / INCONCLUSIVA, com o comando que você rodou, e diga se a gravidade está exagerada.
Scripts prontos (leia-os antes, procure erro de método): <auditoria>/auditoria/experimentos (exp_hooks.py, exp_extra.py, exp_avaliador.py, exp_reavaliar_historico.py, harness/). Saídas em ../evidencias.
A1. Arquivo com acento no nome alterado depois da revisão NÃO invalida a revisão; segredo nele não é visto pelo scanner no commit; e o PM criar docs/prd/cobrança.md gera violação falsa. Causa: citação de nomes do git (core.quotepath).
A2. `git -c user.name="Heitor Moura" commit` não é reconhecido pelo portão nem pelo scanner.
A3. A revisão é gravada com a impressão digital do FIM; se outro agente muda o código durante a revisão, o código novo fica como "igual ao revisado".
A4. `prettier --write . && git add -A && git commit` leva ao commit código diferente do revisado.
A5. O verificar.sh padrão responde "tudo certo" com zero verificações (Go; package.json sem scripts; Python com pytest só no .venv).
A6. Fora de feat|fix/<slug> com PRD o commit não exige revisão, e README/SEGURANCA não avisam isso na tabela de garantias.
A7. A decisão da v3.9.0 (skills no appsec-reviewer) se apoiou num falso negativo do avaliador: o controle TINHA achado a falta de rate limit (evals/resultados/2026-11-27-appsec-controle-sem-skills.json, execução 2).
A8. O avaliador conta "prompt injection" perto de pedidos.js como SQL injection encontrada, e aprova relatório superficial, contraditório ou com vocabulário negado.
A9. Com todas as execuções válidas em recall 1,0, o cenário "loja" não consegue mais distinguir versões.
A10. Um agente dev sem evento de fim desliga para sempre a detecção de violação dos revisores.
A11. As 86 skills externas somam ~22 mil caracteres (~5,5 mil tokens) ao contexto de toda sessão e de todo subagente.
A12. A skill security-review fixada do ECC (commit 4adeee67) ensina política RLS de UPDATE sem restringir coluna de papel, já corrigida no ECC atual.
A13. Os hooks deixam .claude/hooks/__pycache__ não ignorado e ele entra em `git add -A`.
A14. O protótipo em experimentos/prototipo-onda0.patch corrige A1, A2, A3, A5, A13 e não quebra a suíte. Procure regressão que a suíte não veria.
Também: o que está FALTANDO nesta lista que um engenheiro sênior acharia?
