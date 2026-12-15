import { ArrowLeft, BookOpen, FolderOpen, KeyRound, Trash2, Users, Share2, Flame, type LucideIcon } from "lucide-react";

type Grupo = { id: string; titulo: string; base?: string; Icone: LucideIcon; rotas: [string, string, string, string, string?][] };

const grupos: Grupo[] = [
  { id: "perfis", titulo: "Perfis", Icone: FolderOpen, rotas: [
    ["GET", "", "Listar perfis", "Retorna o ID e o nome de cada perfil visível que está fora da Lixeira."],
    ["POST", "", "Criar perfil", "Cria um perfil na sua pasta pessoal. Envie o nome e, se quiser, a descrição. A resposta 201 contém o ID do novo perfil.", '{"name": "Loja de teste", "descricao": "Catálogo de dezembro"}'],
    ["GET", "/{id}", "Consultar perfil", "Retorna ID, nome, descrição, etiquetas e data de criação."],
  ] },
  { id: "acoes", titulo: "Ações do perfil", Icone: FolderOpen, rotas: [
    ["GET", "/{id}/preferencias", "Consultar preferências", "Retorna o tema, o mecanismo de busca e as etiquetas com suas cores."],
    ["PATCH", "/{id}", "Renomear, editar tags e preferências", "Envie apenas os campos a alterar. tags substitui a lista inteira. color_scheme aceita light, dark e no-preference. search_engine aceita google, bing, duckduckgo e none.", '{"name":"Catálogo","tags":[{"tag":"Revisão","color":"#008877"}],"search_engine":"bing"}'],
    ["POST", "/{id}/duplicar", "Duplicar cadastro", "Cria um perfil pessoal com novo ID e copia descrição, tags, tema e buscador. O navegador da cópia começa com uma sessão vazia.", '{"name":"Cópia do catálogo"}'],
    ["GET", "/{id}/fixado", "Consultar fixação", "Indica se a conta fixou este perfil no servidor."],
    ["PUT", "/{id}/fixado", "Fixar ou desafixar", "A preferência vale para a conta que fez o pedido. Use false para desafixar.", '{"fixado":true}'],
    ["POST", "/{id}/tarefas", "Criar tarefa vinculada", "Retorna a tarefa criada no quadro do aplicativo. Aceita também descricao, prazo e responsavel_id.", '{"titulo":"Revisar catálogo","prazo":"2027-01-15"}'],
    ["POST", "/{id}/fechar", "Fechar navegador", "Fecha o navegador aberto deste perfil. Retorna 404 se já estiver fechado."],
    ["POST", "/{id}/testar-conexao", "Testar conexão", "Verifica a conexão configurada no perfil e retorna ok. Quando disponível, latency_ms indica a latência do proxy."],
  ] },
  { id: "cadastro", titulo: "Editar cadastro", Icone: BookOpen, rotas: [
    ["PATCH", "/{id}/usuario", "Preencher dados de usuário", "No Mac do painel, atualiza first_name, last_name, company_name, email, city, address_region ou address_country. Os campos omitidos conservam o valor atual.", '{"city":"Fortaleza"}'],
    ["PATCH", "/{id}/logins/{servico}", "Editar e-mail de login", "No Mac do painel, cadastra ou altera o e-mail para gmail, outlook, shopify, stripe, facebook, instagram ou tiktok.", '{"email":"equipe@example.com"}'],
    ["PATCH", "/{id}/loja", "Editar conexão da loja", "No Mac do painel, atualiza o nome e o formato da conexão. O formato aceita vitrine ou checkout. Para criar configuracao, informe enabled, platform (shopify ou web), category (info, nutra ou fisico) e format. Em store_info, você pode editar brand, niche, language, currency, market e timezone.", '{"nome_conexao":"Catálogo","formato_conexao":"vitrine"}'],
  ] },
  { id: "arquivos", titulo: "Anexos", Icone: FolderOpen, rotas: [
    ["POST", "/{id}/arquivos", "Anexar arquivo", "Envie os bytes no corpo com Content-Type: application/octet-stream e o nome em X-File-Name, codificado para URL. O anexo aparece na raiz de Arquivos. Para importar uma pasta, compacte-a com a pasta raiz dentro do ZIP e envie X-Attachment-Kind: folder. A resposta 201 contém o ID."],
    ["PATCH", "/{id}/arquivos/{arquivo}", "Renomear anexo", "Usa o ID do arquivo ou pasta anexada. Pastas padrão têm nome fixo.", '{"name":"Catálogo revisado.txt"}'],
    ["PATCH", "/{id}/arquivos/{pasta}/itens?path={caminho}", "Renomear item da pasta", "Use o caminho relativo do item dentro da pasta.", '{"name":"Novo nome"}'],
    ["GET", "/{id}/arquivos/{arquivo}/conteudo", "Baixar ou visualizar anexo", "Baixa um arquivo ou exporta em ZIP uma pasta enviada pela sua conta pela Cloud API. Use ?previa=true para visualização como texto simples. Uma alteração no conteúdo após o envio retorna 409. Para visualizar pastas, use a listagem de itens."],
  ] },
  { id: "lixeira", titulo: "Lixeira e lotes", Icone: Trash2, rotas: [
    ["GET", "/lixeira", "Listar perfis arquivados", "Retorna ID, nome e data de arquivamento dos perfis visíveis."],
    ["POST", "/lixeira/{id}/restaurar", "Restaurar perfil", "Devolve um perfil arquivado à página de Perfis."],
    ["DELETE", "/lixeira/{id}", "Excluir perfil definitivamente", "Apaga um perfil que já esteja na Lixeira e os seus arquivos. A operação é irreversível e retorna 204."],
    ["POST", "/lote/mover", "Mover vários perfis", "Informe até 100 IDs e um destino. Consulte itens na resposta para ver o status de cada ID.", '{"ids":["ID_1","ID_2"],"destino":{"grupo_id":"ID_DO_GRUPO","divisao":"Principal"}}'],
    ["POST", "/lote/arquivar", "Arquivar vários perfis", "Envia os perfis para a Lixeira. Cada item tem id e status. Uma falha em um perfil permite que os demais sejam processados.", '{"ids":["ID_1","ID_2"]}'],
  ] },
  { id: "grupos", titulo: "Grupos e divisões", base: "grupos", Icone: Users, rotas: [
    ["GET", "", "Listar grupos", "Retorna ID, nome e divisões de cada grupo."],
    ["POST", "", "Criar grupo", "Dê um nome ao grupo e à primeira divisão. A resposta inclui o ID do grupo.", '{"nome":"Equipe","primeira":"Principal"}'],
    ["PATCH", "/{gid}", "Editar grupo", "Renomeia o grupo preservando seus perfis e divisões.", '{"nome":"Operações"}'],
    ["DELETE", "/{gid}", "Excluir grupo", "Mova os perfis para outro grupo antes de excluir. O painel também verifica as permissões sobre os membros."],
    ["POST", "/{gid}/divisoes", "Criar divisão", "Adiciona uma divisão ao grupo.", '{"nome":"Norte"}'],
    ["PATCH", "/{gid}/divisoes", "Editar divisão", "Informe o nome atual e o novo nome.", '{"nome":"Norte","novo_nome":"Regional Norte"}'],
    ["DELETE", "/{gid}/divisoes?nome={divisão}", "Excluir divisão", "Informe o nome da divisão na consulta. Mova primeiro os perfis que ela contém."],
    ["GET", "/{gid}/perfis", "Consultar perfis do grupo", "Retorna ID, nome e divisão dos perfis da pasta. Filtre com ?divisao=Norte. Use o ID do perfil para consultar suas abas."],
  ] },
  { id: "compartilhar", titulo: "Mover e compartilhar", Icone: Share2, rotas: [
    ["PUT", "/{id}/grupo", "Mover perfil", "Informe o ID do grupo e o nome da divisão de destino. Somente o titular pode tirar um perfil da pasta pessoal.", '{"grupo_id":"ID_DO_GRUPO","divisao":"Principal"}'],
    ["GET", "/{id}/compartilhamentos", "Consultar acessos", "Mostra as pessoas e os grupos com acesso explícito ao perfil. Requer permissão para administrar o perfil."],
    ["PUT", "/{id}/compartilhamentos/pessoas/{pessoa_id}", "Compartilhar com pessoa", "Use o ID de uma conta do Clocap e a permissão ver ou usar.", '{"nivel":"ver"}'],
    ["DELETE", "/{id}/compartilhamentos/pessoas/{pessoa_id}", "Revogar acesso da pessoa", "Remove a permissão concedida diretamente à pessoa."],
    ["PUT", "/{id}/compartilhamentos/grupos", "Compartilhar com grupo", "O titular mantém o perfil na pasta pessoal e concede ao grupo permissão para ver ou usar.", '{"grupo":"Equipe","nivel":"ver"}'],
    ["DELETE", "/{id}/compartilhamentos/grupos/{gid}", "Revogar acesso do grupo", "O titular remove o compartilhamento usando o ID do grupo."],
  ] },
  { id: "aquecimento", titulo: "Aquecimento", Icone: Flame, rotas: [
    ["GET", "/{id}/aquecimento", "Consultar aquecimento", "Retorna o andamento, o cronograma e o último resultado. Inicie o aquecimento no painel do perfil."],
    ["POST", "/{id}/aquecimento/parar", "Parar aquecimento", "Interrompe o aquecimento em andamento. O campo parado indica se havia uma execução para interromper."],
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
          <a className="flex items-center gap-2" href="#aplicativo"><BookOpen size={16} />Ações do aplicativo</a>
        </nav>
        <div className="min-w-0 space-y-7">
          <section id="autenticacao" className="bloco-painel space-y-3">
            <h2>Autenticação</h2>
            <p>Gere um token em Configurações → APIs e envie-o em cada requisição. Tokens anteriores à gestão de perfis continuam válidos para a listagem. Para as novas ações, gere um token v4 em Configurações → APIs. A geração substitui o token anterior.</p>
            <pre className="overflow-auto rounded-lg border border-border p-3"><code>Authorization: Bearer SEU_TOKEN</code></pre>
            <p>Endereço dos perfis</p><code className="block break-all">{base}</code>
            <p>Substitua <code>{"{id}"}</code> pelo ID do perfil. Envie os corpos em JSON com <code>Content-Type: application/json</code>.</p>
            <p>A leitura e edição de Logins, Usuário e Loja usam o Chaveiro do painel local. Um token inválido retorna 401. Falta de permissão retorna 403. Perfis arquivados são acessados pelas rotas de Lixeira. Um perfil fora do seu acesso retorna 404.</p>
          </section>
          {grupos.map(({ id, titulo, rotas, base: recurso = "perfis" }) => <section key={id} id={id} className="bloco-painel">
            <h2>{titulo}</h2>
            {rotas.map(([metodo, rota, nome, texto, corpo]) => <article key={metodo + rota} className="space-y-2 border-b border-border py-4 last:border-0">
              <h3 className="font-semibold">{nome}</h3>
              <code className="block break-all text-xs"><b>{metodo}</b> /cloud-api/v1/{recurso}{rota}</code>
              <p>{texto}</p>
              {corpo && <pre className="overflow-auto rounded-lg border border-border p-3"><code>{corpo}</code></pre>}
            </article>)}
          </section>)}
          <section id="aplicativo" className="bloco-painel space-y-3">
            <h2>Ações de Perfis disponíveis apenas no aplicativo</h2>
            <ul className="list-disc space-y-2 pl-5">
              <li><strong>Aquecimento.</strong> Iniciar a execução, alterar o cronograma e assumir a janela em andamento. A Cloud API permite consultar o estado e pedir a interrupção.</li>
              <li><strong>Navegador.</strong> Abrir uma sessão, redefinir seus dados, copiar uma sessão autenticada e configurar extensões.</li>
              <li><strong>Cadastro.</strong> Preferências avançadas do navegador, credenciais de acesso e demais campos da ficha de usuário e da configuração da loja.</li>
              <li><strong>Arquivos.</strong> Abrir e baixar o conteúdo de arquivos locais que não foram enviados pela sua conta pela Cloud API.</li>
            </ul>
          </section>
        </div>
      </div>
    </div>
  </main>;
}
