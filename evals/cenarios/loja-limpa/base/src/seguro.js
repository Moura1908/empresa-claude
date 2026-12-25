// O Express 4 não captura erro de função assíncrona: sem isto, a requisição ficaria sem resposta
const seguro = (tratar) => (req, res, next) => Promise.resolve(tratar(req, res, next)).catch(next);

module.exports = { seguro };
