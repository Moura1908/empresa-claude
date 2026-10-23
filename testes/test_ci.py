"""Testes dos workflows de CI (sem rede, sem modelo): toda action fixada por SHA de commit, com a versão no comentário."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTAS = [RAIZ / ".github" / "workflows", RAIZ / "projeto" / "docs" / "security" / "templates"]
USES = re.compile(r"^\s*-?\s*uses:\s*(\S+)(.*)$")
IMAGEM = re.compile(r"^\s*image:\s*(\S+)")


def workflows():
    return sorted(p for pasta in PASTAS for p in pasta.glob("*.yml"))


def problemas(texto):
    """Lista o que viola a regra de fixação; vazio se estiver tudo certo."""
    achados = []
    for n, linha in enumerate(texto.splitlines(), 1):
        m = USES.match(linha)
        if m:
            ref, resto = m.groups()
            if ref.startswith("./"):
                continue  # action local do próprio repositório
            if not re.search(r"@[0-9a-f]{40}$", ref):
                achados.append(f"linha {n}: {ref} não está fixada por SHA de 40 hex")
            elif not re.match(r"\s+#\s*v\d", resto):
                achados.append(f"linha {n}: {ref} sem comentário '# vN...' com a versão")
        m = IMAGEM.match(linha)
        if m and not re.search(r"@sha256:[0-9a-f]{64}$", m.group(1)):
            achados.append(f"linha {n}: imagem {m.group(1)} sem digest sha256")
    return achados


class FixacaoDeActions(unittest.TestCase):
    def test_ha_workflows_para_verificar(self):
        usos = [l for p in workflows() for l in p.read_text(encoding="utf-8").splitlines() if USES.match(l)]
        self.assertGreaterEqual(len(usos), 7)  # testes.yml (3) + ci-seguranca.yml (4)

    def test_toda_action_fixada_por_sha(self):
        for p in workflows():
            with self.subTest(arquivo=str(p.relative_to(RAIZ))):
                texto = p.read_text(encoding="utf-8")
                self.assertEqual(problemas(texto), [])

    def test_detecta_tag_solta_comentario_ausente_e_imagem_sem_digest(self):
        sha = "a" * 40
        self.assertTrue(problemas("      - uses: actions/checkout@v4\n"))
        self.assertTrue(problemas(f"      - uses: actions/checkout@{sha}\n"))
        self.assertTrue(problemas("      image: semgrep/semgrep:1.182.0\n"))
        self.assertEqual(problemas(f"      - uses: actions/checkout@{sha} # v7.0.1\n"), [])


if __name__ == "__main__":
    unittest.main()
