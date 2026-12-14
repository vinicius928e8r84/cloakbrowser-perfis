export function rotuloDoPapel(papel?: string): string {
  switch (papel) {
    case "fundador":
      return "Admin";
    case "admin":
      return "Usuário Pro";
    case "plus":
      return "Usuário Plus";
    case "essencial":
      return "Usuário Essencial";
    case "leitor":
      return "Leitor";
    default:
      return "Membro";
  }
}
