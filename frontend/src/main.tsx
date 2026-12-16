import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./styles/globals.css";
import "./styles/clocap.css";
import "./styles/painel.css";
import "./styles/paridade.css";
import "./styles/quadros.css";
import "./styles/alternadores.css";
import "./styles/sistema.css";
import "./styles/editor.css";
import "./styles/equipe.css";
import "./styles/operacoes.css";
import "./styles/hierarquia.css";
import "./styles/arquivos.css";
import "./styles/ajustes.css";
import "./styles/organizacao.css";
import "./styles/buscas.css";
import "./styles/seletores.css";
import "./styles/calendario.css";
import "./styles/segmentados.css";
import "./styles/escolhas.css";
import "./styles/abaixo.css";
import "./styles/expansoes.css";
import "./styles/medidas.css";
import "./styles/medidasPerfil.css";
import "./styles/medidasLojas.css";
import "./styles/medidasModais.css";
import "./styles/listas.css";
import { instalarExpansoes } from "./lib/expansoes";
import { instalarListas } from "./lib/listasSuspensas";
import { instalarFoco } from "./lib/focoDoDialogo";

const desinstalar = instalarListas();
const removerFoco = instalarFoco();
const removerExpansoes = instalarExpansoes();
if (import.meta.hot) import.meta.hot.dispose(() => { desinstalar(); removerFoco(); removerExpansoes(); });

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
