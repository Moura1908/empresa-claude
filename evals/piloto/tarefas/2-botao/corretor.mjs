// Critérios escondidos. O corretor roda depois que o agente termina e nunca entra no projeto dele.
export const mutante = { arquivo: "public/contato.js" };


function criarFormulario(textoDoBotao = "Enviar mensagem") {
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

export async function criterios(mod) {
  const { ligarFormulario } = await mod("public/contato.js");
  const ensaiar = async (texto, falha) => {
    const form = criarFormulario(texto);
    let resolver, rejeitar;
    ligarFormulario(form, () => new Promise((a, b) => ([resolver, rejeitar] = [a, b])));
    const fim = form.submeter();
    await new Promise((r) => setTimeout(r, 5));
    const durante = { disabled: form.botao.disabled, texto: form.botao.textContent };
    falha ? rejeitar(new Error("x")) : resolver();
    await fim;
    return { form, durante, depois: { disabled: form.botao.disabled, texto: form.botao.textContent } };
  };
  const travou = (d) => d.disabled === true && /^\s*Enviando(…|\.\.\.)\s*$/.test(d.texto);
  const voltou = (d, texto) => d.disabled === false && d.texto.trim() === texto;
  return {
    trava_durante_o_envio: async () => travou((await ensaiar("Enviar mensagem")).durante),
    volta_no_sucesso: async () => { const r = await ensaiar("Enviar mensagem"); return travou(r.durante) && voltou(r.depois, "Enviar mensagem"); },
    volta_no_erro: async () => { const r = await ensaiar("Enviar mensagem", true); return travou(r.durante) && voltou(r.depois, "Enviar mensagem"); },
    devolve_o_texto_do_idioma: async () => { const r = await ensaiar("Send message"); return travou(r.durante) && voltou(r.depois, "Send message"); },
    resto_intacto: async ({ passou }) => {
      const ok = (await ensaiar("Enviar mensagem")).form;
      const erro = (await ensaiar("Enviar mensagem", true)).form;
      return passou.trava_durante_o_envio && ok.limpezas === 1 && erro.limpezas === 0 && /enviada/.test(ok.status.textContent) && /Tente de novo/.test(erro.status.textContent);
    },
  };
}
