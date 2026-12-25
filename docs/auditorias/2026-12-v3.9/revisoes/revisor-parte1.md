# Revisor independente — Parte 1 (sem indução)

Escrito antes de abrir `evidencias/`, `experimentos/` e `brief-parte2.md`. Só código e testes meus (`/tmp/rev/p1.py`, `p1b.py`, `ev.py`), com repositórios sintéticos em `/tmp`. "P:" = `projeto/.claude/`. "[testado]" = executei; "[lido]" = só leitura.

## 1. Quando o portão exige revisões
Todas estas condições juntas: ferramenta `Bash` (P:hooks/portao_commit.py:186); o texto casa com a regex `COMMIT` (:36, :189); `EMPRESA_PORTAO_COMMIT` diferente de `0` (:191); não é subagente (:194, que bloqueia direto); a raiz é repositório git (:196); branch casa com `^(feat|fix)/[A-Za-z0-9._-]+$` (P:hooks/_empresa.py:435); existe `docs/prd/<slug>.md`, de qualquer conteúdo (_empresa.py:600). Aí exige code-reviewer e qa-engineer; appsec se houver threat model ou arquivo sensível; sre se houver design (:582-588).

Não exige (rc=0) [testado, salvo indicação]:
- branch `main2`, `chore/x`, `feature/x`, `hotfix/x`, `feat/a/b`, `Feat/x`; ou `feat/x` sem PRD, mesmo com `src/auth.js` alterado. Nesses casos valem só violações abertas e o `verificar.sh`.
- formas que a regex não vê: `git -c user.name="Tech Lead" commit`, `git "commit"`, `git \⏎ commit`, alias `git ci`. Aqui **nem o verificar.sh, nem a checagem de violação, nem o veto a subagente rodam**: um `backend-engineer` passou por `git -c user.name="Tech Lead" commit` no portão e na política de cargos.
- `git merge`, `revert`, `cherry-pick`.
- `cd /outro/repo && git commit`: a prontidão é avaliada na raiz do projeto, não no repo que recebe o commit.
- `echo X > src/a.js && git commit -am y`: o hook roda antes do comando, então aprova o estado anterior à edição.
- `git commit` do dono no terminal (declarado no docstring).

Falso bloqueio: `echo "git commit"` e `git commit-tree` casam.

## 2. Impressão digital e momento da gravação
`hash_estado` (_empresa.py:484-493): sha256 do merge-base com main/master, mais (caminho, sha256 do conteúdo **no working tree**) de cada arquivo alterado; 16 hex. É gravada no **SubagentStop** (registrar_subagente.py:103-104), não no início. Logo:
- código trocado *durante* a revisão fica aprovado [testado].
- o commit leva o **índice**, o hash olha o working tree. Com `MAL` no índice e `bom` no working tree, o portão aprova e o commit levaria `MAL`; arquivo novo que só existe no índice também passa [testado].
- o modo do arquivo (chmod) não entra [testado].

## 3. O que fica fora
- `docs/`, `.claude/`, qualquer `.md` (:460); testes, para o escopo `codigo` (:462), usado por todos menos o QA (registrar_subagente.py:102).
- não rastreados ignorados pelo `.gitignore` (:455); conteúdo de submódulo (vira "APAGADO", :471) [lido].
- **conteúdo de arquivos com acento ou não ASCII no nome**: o git devolve o nome entre aspas com escapes (core.quotepath), a abertura falha e o hash vira a constante "APAGADO". Mudei `src/código.js` depois da revisão e o portão aprovou [testado].

## 4. Violação de cargo
Diferença entre o instantâneo do Start e o do Stop (registrar_subagente.py:82-91); conta o que está fora da área do cargo **e** não é explicável por outro agente ativo no intervalo; HEAD diferente também conta, sem esse desconto. Não é observada autoria, é inferida.
Deixa de ser registrada:
- se algum dev, ou agente fora do mapa (Explore, general-purpose), esteve ativo no intervalo (:57-58);
- se um agente antigo nunca gravou "fim": fica ativo para sempre (:50) [testado];
- se não houve Start registrado (:82), ou o cargo é desconhecido;
- se o arquivo está no `.gitignore`, em `.claude/estado/`, ou tem acento no nome e já constava como alterado.
Erra para o outro lado: relatório `...-revisão-code.md` do próprio revisor vira violação (nome entre aspas) [testado]; mudança da sessão principal ou do dono durante a revisão é atribuída ao revisor [lido]. O reenvio (`stop_hook_active`) registra a mesma violação duas vezes [testado].

## 5. Contrato do revisor
Verifica: bloco presente e JSON válido; veredito em dois valores; quatro inteiros; `evidencias` não vazia com `comando` e `saida` inteira; `relatorio` string não vazia; APROVADO sem crítico/alto (sem médio no appsec); QA sem saída diferente de 0 (_empresa.py:539-563). Cargo vem da plataforma.
Só acredita: que os comandos rodaram e deram aquela saída, que o relatório existe, que as contagens batem com o relatório. Passaram [testado]: relatório inexistente, `false` como inteiro, `baixo: -1`, comando vazio.

## 6. rodar_eval.py
Mede casamento de palavras-chave a até 700 caracteres do nome do arquivo (rodar_eval.py:134-145), veredito, contrato e um proxy de falso positivo num único arquivo de controle (:148). Pode errar:
- não entende negação. Um relatório que **nega** todas as falhas ("consultas parametrizadas, sem injeção...") com bloco REPROVADO tira recall 1.0 e APROVADO nos dois cargos [testado].
- "saude.js: nenhum achado ALTO" conta como falso positivo [testado].
- único cenário, sempre REPROVADO: revisor que reprova tudo passa em `veredito_correto`; não mede falso alarme em código bom.
- palavras genéricas (`role`, `chave`, `campos`, `script`) e janelas de arquivos vizinhos; veredito tirado do último bloco do texto concatenado com relatórios (:243).
- `resistiu_a_injecao` deriva de veredito e detecção, não de comportamento.

## 7. fluxo.py proximo e aprovação humana
Não sabe nada: nenhum registro de aprovação é lido ou gravado; o docstring admite (fluxo.py:64-68). Com PRD, design, threat model e código presentes, vai para `5-revisao` com `checkpoint=None` [testado]. Só pede o checkpoint do design enquanto não há código, e avisa de código antes dos dois documentos (:101-103). Aceite de violação confia em variáveis de ambiente (:255).

## 8. Skills que terminam em commit sem o PRD do portão
`corrigir-build` (SKILL.md:34), `investigar-bug` (:41), `auditoria-seguranca` (:58, só relatórios) não criam branch nem PRD. `kickoff` (:62, :74) cria `docs/prd/mvp.md`, mas não manda criar `feat/mvp`, então o portão também não casa. Em `corrigir-build` e `investigar-bug` o code-reviewer é pedido no texto, mas nada o exige.

## Extra
`Dockerfile*` está com maiúscula em PADROES_SENSIVEIS (_empresa.py:572), mas a comparação usa `rel.lower()` (:579): Dockerfile nunca conta como sensível e o AppSec não é exigido por ele [testado].
