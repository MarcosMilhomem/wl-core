/**
 * Validação da troca de senha, isolada da tela.
 *
 * Espelha as regras do backend (`app/modules/auth/service.py::trocar_senha`) para que
 * o erro apareça antes de rodar a requisição — mas a validação que vale é sempre a da
 * API; isto é só para poupar uma ida e volta óbvia.
 */
export type ErroSenha = { campo: 'nova' | 'confirmacao'; mensagem: string };

export function validarTrocaSenha(
  senhaAtual: string,
  senhaNova: string,
  confirmacao: string,
): ErroSenha[] {
  const erros: ErroSenha[] = [];

  if (senhaNova.length < 8) {
    erros.push({ campo: 'nova', mensagem: 'A nova senha precisa de pelo menos 8 caracteres.' });
  }
  if (senhaNova && senhaNova === senhaAtual) {
    erros.push({ campo: 'nova', mensagem: 'A nova senha precisa ser diferente da atual.' });
  }
  if (confirmacao && senhaNova !== confirmacao) {
    erros.push({ campo: 'confirmacao', mensagem: 'A confirmação não bate com a nova senha.' });
  }

  return erros;
}
