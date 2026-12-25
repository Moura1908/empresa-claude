# Como contribuir

Obrigado pelo interesse. Este pacote controla o que agentes podem fazer no código de alguém, então toda mudança precisa vir com prova.

## Relatar um problema

[Abra uma issue](https://github.com/Moura1908/empresa-claude/issues/new/choose) com o que aconteceu, o que você esperava e o menor caso que reproduz. Tire senhas, tokens e nomes de clientes dos logs. Falha de segurança tem outro caminho: [SECURITY.md](SECURITY.md).

## Propor uma mudança

1. Crie uma branch `fix/<assunto>` ou `feat/<assunto>`.
2. Para corrigir um defeito, escreva primeiro o teste que falha.
3. Faça uma mudança só. Prompt, modelo e hook seguem o [ciclo de melhorias](docs/melhorias.md).
4. Rode a suíte:

   ```bash
   pip install pyyaml
   python3 -m unittest discover -s testes
   ```

5. Se mexeu em hook ou no `fluxo.py`, rode também com o Claude Code de verdade. Não usa conta nem crédito:

   ```bash
   cd testes && EMPRESA_CLAUDE_LOCAL=1 python3 -m unittest test_claude_roteirizado -v
   ```

6. Abra o PR dizendo o que mudou, como testou e **o que não testou**.

## O que não entra

- Texto que promete mais do que o código cumpre. Há testes que comparam a documentação com o código.
- Dependência nova sem necessidade: os hooks usam só a biblioteca padrão do Python.
- Afrouxar uma proteção para um teste passar.
- Código, prompt ou skill de terceiros sem licença compatível e origem registrada.
