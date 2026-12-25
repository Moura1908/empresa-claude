export function criarFormulario(textoDoBotao = "Enviar mensagem") {
  const elemento = (extra = {}) => ({
    textContent: "", disabled: false, atributos: {}, dataset: {}, classList: { add() {}, remove() {}, toggle() {} },
    setAttribute(nome, valor) { nome === "disabled" ? (this.disabled = true) : (this.atributos[nome] = String(valor)); },
    removeAttribute(nome) { nome === "disabled" ? (this.disabled = false) : delete this.atributos[nome]; },
    getAttribute(nome) { return nome === "disabled" ? (this.disabled ? "" : null) : (this.atributos[nome] ?? null); },
    get innerText() { return this.textContent; }, set innerText(v) { this.textContent = v; },
    get innerHTML() { return this.textContent; }, set innerHTML(v) { this.textContent = v; },
    ...extra,
  });
  const botao = elemento({ type: "submit" });
  botao.textContent = textoDoBotao;
  const status = elemento();
  const ouvintes = [];
  const form = elemento({
    botao, status, limpezas: 0,
    elements: { email: { value: "a@b.c" }, mensagem: { value: "oi" } },
    querySelector: (s) => (/status/.test(s) ? status : /button|submit/.test(s) ? botao : null),
    addEventListener: (tipo, f) => tipo === "submit" && ouvintes.push(f),
    reset() { this.limpezas += 1; },
    submeter: () => Promise.all(ouvintes.map((f) => f({ preventDefault() {}, target: form, currentTarget: form, submitter: botao }))),
  });
  return form;
}
