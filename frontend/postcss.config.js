import tailwind from "@tailwindcss/postcss";
import autoprefixer from "autoprefixer";
import coresDoTema from "./coresDoTema.js";

export default { plugins: [tailwind(), autoprefixer(), coresDoTema] };
