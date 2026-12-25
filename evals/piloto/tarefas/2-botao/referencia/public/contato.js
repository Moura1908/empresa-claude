export function ligarFormulario(form, enviar) {
  const status = form.querySelector("[data-status]");
  const botao = form.querySelector("button[type=submit]");
  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const texto = botao.textContent;
    status.textContent = "";
    botao.disabled = true;
    botao.textContent = "Enviando…";
    try {
      await enviar({ email: form.elements.email.value, mensagem: form.elements.mensagem.value });
      status.textContent = "Mensagem enviada.";
      form.reset();
    } catch {
      status.textContent = "Não deu para enviar. Tente de novo.";
    } finally {
      botao.disabled = false;
      botao.textContent = texto;
    }
  });
}
