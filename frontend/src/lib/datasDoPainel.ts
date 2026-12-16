export function dataCivil(ano: number, mes: number, dia: number) {
  const data = new Date(0);
  data.setHours(12, 0, 0, 0);
  data.setFullYear(ano, mes, dia);
  return data;
}

export function dataLocal(data: Date) {
  return [String(data.getFullYear()).padStart(4, "0"), String(data.getMonth() + 1).padStart(2, "0"), String(data.getDate()).padStart(2, "0")].join("-");
}

export function exibirData(valor: string) {
  return /^\d{4}-\d{2}-\d{2}$/.test(valor) ? valor.split("-").reverse().join("/") : valor;
}

export function digitarData(valor: string) {
  if (/^\d{4}-\d{2}-\d{2}$/.test(valor)) return exibirData(valor);
  if (!/^[\d/]{1,10}$/.test(valor)) return valor;
  const numeros = valor.replaceAll("/", "");
  if (numeros.length > 8 || /\/$/.test(valor)) return valor;
  return numeros.replace(/^(\d{2})(\d)/, "$1/$2").replace(/^(\d{2}\/\d{2})(\d)/, "$1/$2");
}

export function lerData(texto: string) {
  const partes = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(texto);
  if (!partes) return "";
  const [, dia, mes, ano] = partes;
  const valor = [ano, mes, dia].join("-");
  return Number(ano) > 0 && dataLocal(dataCivil(Number(ano), Number(mes) - 1, Number(dia))) === valor ? valor : "";
}
