import { ArrowLeft, BookOpen, FolderOpen, KeyRound, Trash2, type LucideIcon } from "lucide-react";

type Grupo = { id: string; titulo: string; Icone: LucideIcon; rotas: [string, string, string, string, string?][] };

const grupos: Grupo[] = [
  { id: "perfis", titulo: "Perfis", Icone: FolderOpen, rotas: [
    ["GET", "", "Listar perfis", "Retorna o ID e o nome de cada perfil visível que está fora da Lixeira."],
    ["POST", "", "Criar perfil", "Cria um perfil na sua pasta pessoal. Envie o nome e, se quiser, a descrição. A resposta 201 contém o ID do novo perfil.", '{"name": "Loja de teste", "descricao": "Catálogo de dezembro"}'],
    ["GET", "/{id}", "Consultar perfil", "Retorna ID, nome, descrição, etiquetas e data de criação."],
  ] },
  { id: "secoes", titulo: "Abas do perfil", Icone: BookOpen, rotas: [
    ["GET", "/{id}/logins", "Logins", "Lista o serviço e o e-mail de cada login cadastrado. Senhas e fatores de autenticação ficam no painel local."],
    ["GET", "/{id}/usuario", "Usuário", "Consulta nome, sobrenome, empresa, e-mail, cidade, região e país."],
    ["GET", "/{id}/loja", "Loja", "Consulta a conexão da loja, plataforma, categoria, formato e configuração do catálogo."],
    ["GET", "/{id}/contestacao", "Contestação", "A aba ainda não tem registros. A resposta contém a lista registros vazia."],
    ["GET", "/{id}/arquivos", "Arquivos", "Lista anexos e pastas com ID, nome, tipo, tamanho em bytes e estado."],
    ["GET", "/{id}/arquivos/{pasta}/itens", "Conteúdo de uma pasta", "Use o ID da pasta. Para listar uma subpasta, envie o caminho relativo no parâmetro de consulta path. A resposta lista nomes e caminhos."],
  ] },
  { id: "descricao", titulo: "Descrição", Icone: BookOpen, rotas: [
    ["GET", "/{id}/descricao", "Ler descrição", "Retorna o texto salvo no perfil."],
    ["PUT", "/{id}/descricao", "Editar descrição", "Substitui o texto. Requer permissão de edição.", '{"descricao": "Catálogo atualizado"}'],
    ["DELETE", "/{id}/descricao", "Excluir descrição", "Limpa o texto do perfil e responde com o código 204. Requer permissão de edição."],
  ] },
  { id: "exclusoes", titulo: "Exclusões", Icone: Trash2, rotas: [
    ["DELETE", "/{id}", "Enviar perfil para a Lixeira", "Arquiva o perfil inteiro. Ele sai da listagem e pode ser restaurado na Lixeira do Clocap."],
    ["DELETE", "/{id}/tags/{tag}", "Remover uma etiqueta", "Informe o texto da etiqueta do perfil."],
    ["DELETE", "/{id}/usuario/{campo}", "Limpar um campo do usuário", "Use o nome do campo, por exemplo city ou company_name."],
    ["DELETE", "/{id}/logins/{servico}", "Remover um login", "Informe o serviço cadastrado, por exemplo gmail, outlook ou shopify. Também remove os dados de acesso desse login."],
    ["DELETE", "/{id}/logins/{servico}/{campo}", "Limpar um campo do login", "Por exemplo, gmail/recovery_email remove apenas o e-mail de recuperação. Use segmentos adicionais para campos de um aplicativo da loja."],
    ["DELETE", "/{id}/loja/{campo}", "Limpar uma informação da loja", "Use nome_conexao, formato_conexao ou configuracao. Para um campo específico, use um caminho como configuracao/store_info/brand. Em product_catalog, use o ID do produto."],
    ["DELETE", "/{id}/arquivos/{arquivo}", "Mover um anexo para a Lixeira", "Use o ID do arquivo ou pasta anexada. As pastas padrão fazem parte do perfil."],
    ["DELETE", "/{id}/arquivos/{pasta}/itens?path={caminho}", "Remover um item de uma pasta", "Use o caminho relativo retornado pela listagem. O item vai para a Lixeira."],
  ] },
];

export const caminhoDocumentacao = "/documentacao/cloud-api";

export function DocumentacaoCloud() {
  const base = window.location.origin + "/cloud-api/v1/perfis";
  return <main className="min-h-dvh bg-surface-0 px-5 py-8 text-sm sm:px-10">
    <div className="mx-auto max-w-5xl">
      <a href="/" className="inline-flex items-center gap-2 font-medium"><ArrowLeft size={16} />Home do Clocap</a>
      <header className="mb-8 mt-6"><h1 className="text-3xl font-semibold tracking-tight">Documentação da Cloud API</h1></header>
      <div className="grid items-start gap-8 md:grid-cols-[180px_1fr]">
        <nav aria-label="Índice da documentação" className="flex flex-wrap gap-3 md:sticky md:top-6 md:flex-col">
          <a href="#autenticacao" className="flex items-center gap-2"><KeyRound size={16} />Autenticação</a>
          {grupos.map(({ id, titulo, Icone }) => <a key={id} className="flex items-center gap-2" href={"#" + id}><Icone size={16} />{titulo}</a>)}
        </nav>
        <div className="min-w-0 space-y-7">
          <section id="autenticacao" className="bloco-painel space-y-3">
            <h2>Autenticação</h2>
            <p>Gere um token em Configurações → APIs e envie-o em cada requisição. Tokens anteriores à gestão de perfis continuam válidos para a listagem. Gere outro para usar as novas operações.</p>
            <pre className="overflow-auto rounded-lg border border-border p-3"><code>Authorization: Bearer SEU_TOKEN</code></pre>
            <p>Endereço dos perfis</p><code className="block break-all">{base}</code>
            <p>Substitua <code>{"{id}"}</code> pelo ID do perfil. Envie os corpos em JSON com <code>Content-Type: application/json</code>.</p>
            <p>As consultas de Logins, Usuário e Loja usam o Chaveiro do painel local. Um token inválido retorna 401. Falta de permissão retorna 403. Um perfil fora do seu acesso ou na Lixeira retorna 404.</p>
          </section>
          {grupos.map(({ id, titulo, rotas }) => <section key={id} id={id} className="bloco-painel">
            <h2>{titulo}</h2>
            {rotas.map(([metodo, rota, nome, texto, corpo]) => <article key={metodo + rota} className="space-y-2 border-b border-border py-4 last:border-0">
              <h3 className="font-semibold">{nome}</h3>
              <code className="block break-all text-xs"><b>{metodo}</b> /cloud-api/v1/perfis{rota}</code>
              <p>{texto}</p>
              {corpo && <pre className="overflow-auto rounded-lg border border-border p-3"><code>{corpo}</code></pre>}
            </article>)}
          </section>)}
        </div>
      </div>
    </div>
  </main>;
}
