# Segurança

## Versões atendidas

Só a versão mais recente da `main` recebe correção.

## Relatar uma falha

Não publique os detalhes numa issue. [Abra uma issue](https://github.com/Moura1908/empresa-claude/issues/new) dizendo apenas que encontrou uma falha de segurança e pedindo um canal privado, sem descrever como explorá-la.

No canal combinado, mande a versão (arquivo `VERSION`), o sistema, a versão do Claude Code, os passos mínimos num projeto descartável e o que um agente conseguiria fazer. Não inclua credenciais nem dados reais.

Este é um projeto pessoal, mantido por uma pessoa: não há prazo garantido de resposta.

## O que conta como falha

Um agente conseguir, com o pacote instalado e o sandbox ativo: commitar código de feature sem revisão válida, escrever fora da área do cargo sem ser detectado, ler um segredo protegido, alterar os próprios controles ou forjar uma aprovação do dono.

Os limites já conhecidos estão em [docs/seguranca.md](docs/seguranca.md#limitações). Contorná-los não é novidade; torná-los menores é bem-vindo.
