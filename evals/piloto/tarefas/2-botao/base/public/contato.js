export function ligarFormulario(form, enviar) {
  const status = form.querySelector("[data-status]");
  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    status.textContent = "";
    try {
      await enviar({ email: form.elements.email.value, mensagem: form.elements.mensagem.value });
      status.textContent = "Mensagem enviada.";
      form.reset();
    } catch {
      status.textContent = "Não deu para enviar. Tente de novo.";
    }
  });
}
