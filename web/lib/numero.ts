/**
 * Formatação e conversão de campos numéricos digitados — moeda e quantidade.
 *
 * O usuário digita como digita no Brasil (vírgula decimal, sem se preocupar com
 * separador de milhar); o campo reformata sozinho ao perder o foco, no padrão do
 * design system (`R$ 1.240,00`). A conversão para o que a API espera — string com
 * ponto decimal, o formato que o `Decimal` do Pydantic exige — acontece só na hora de
 * montar o payload, nunca faz o usuário editar um formato que não é o dele.
 *
 * Sem isso, um preço digitado com vírgula ("12,34") ia direto pro backend e quebrava a
 * validação do `Decimal` lá — `Decimal("12,34")` não é um número válido em Python.
 */
import { deCentavos, paraCentavos } from './carrinho';
import { quantidade } from './formato';

/**
 * `paraCentavos` (de `carrinho.ts`) espera um decimal simples ("12,34" ou "12.34") —
 * não um texto já mascarado com ponto de milhar ("1.234,56"), que é exatamente o que
 * `formatarMoedaAoSair` grava de volta no campo. Sem esta normalização, reabrir o valor
 * já formatado e mandar pra API cortaria os centavos: "1.234,56" seria lido como
 * "1234" + decimal "56" perdendo o "234" do meio.
 *
 * Regra: se há vírgula, ela é o separador decimal e todo ponto antes dela é milhar —
 * a convenção pt-BR. Sem vírgula, um ponto solto já é tratado como decimal por
 * `paraCentavos`, sem mudança.
 */
export function paraCentavosBr(bruto: string): number {
  const texto = bruto.trim();
  const normalizado = texto.includes(',') ? texto.replace(/\./g, '') : texto;
  return paraCentavos(normalizado);
}

/** Centavos (inteiro) → "1.234,56", sem prefixo de moeda — para dentro de um campo. */
export function centavosParaTextoBr(centavos: number): string {
  const negativo = centavos < 0;
  const absCentavos = Math.abs(Math.round(centavos));
  const inteiro = Math.floor(absCentavos / 100);
  const decimais = String(absCentavos % 100).padStart(2, '0');
  const comMilhar = String(inteiro).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  return `${negativo ? '-' : ''}${comMilhar},${decimais}`;
}

/**
 * Reformata um campo de dinheiro ao perder o foco (`onBlur`), não a cada tecla — mexer
 * no texto enquanto a pessoa ainda está digitando empurra o cursor e atrapalha mais do
 * que ajuda. Campo vazio continua vazio: quem cobra o preenchimento é a validação, não
 * a máscara.
 */
export function formatarMoedaAoSair(bruto: string): string {
  if (!bruto.trim()) return '';
  return centavosParaTextoBr(paraCentavosBr(bruto));
}

/** O valor pronto para o payload: sempre ponto decimal, sempre duas casas. */
export function moedaParaApi(bruto: string): string {
  return deCentavos(paraCentavosBr(bruto));
}

/**
 * Aceita vírgula ou ponto como decimal; texto vazio ou inválido vira zero.
 * Mesma normalização de `paraCentavosBr`: uma quantidade fracionada grande também sai
 * de `quantidade()` com ponto de milhar (ex. "1.234,5"), e sem tirar os pontos antes o
 * `Number(...)` veria dois pontos e devolveria `NaN`.
 */
function paraNumeroQuantidade(bruto: string): number {
  const texto = bruto.trim();
  const normalizado = texto.includes(',') ? texto.replace(/\./g, '') : texto;
  const n = Number(normalizado.replace(',', '.'));
  return Number.isFinite(n) ? n : 0;
}

/** Reformata quantidade ao sair do campo: "0.35" → "0,35" (mesma convenção de
 * `lib/formato.ts::quantidade` — inteiro sai sem separador de milhar). */
export function formatarQuantidadeAoSair(bruto: string): string {
  if (!bruto.trim()) return '';
  return quantidade(paraNumeroQuantidade(bruto));
}

/** Quantidade pronta para o payload — string decimal simples, sem separador de milhar. */
export function quantidadeParaApi(bruto: string): string {
  return String(paraNumeroQuantidade(bruto));
}

/**
 * Só dígitos — para inteiros pequenos como dia de vencimento ou duração em minutos.
 * Filtra a cada tecla, e não só ao sair: aqui não existe "formatar", só recusar o que
 * não é dígito antes de chegar ao estado do campo.
 */
export function filtrarInteiro(bruto: string): string {
  return bruto.replace(/\D/g, '');
}
