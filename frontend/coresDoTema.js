// A mesma paleta atende às classes do Tailwind e ao CSS das telas.
const grupos = {
  "#352741": ["#f1ebff"],
  "#16191f": ["#fff", "#ffffff", "white", "var(--color-white)", "#fafbfc"],
  "#101216": ["#f6f7fa", "#f6f8fa", "#f8f9fb", "var(--color-slate-50)", "var(--color-gray-50)"],
  "#252a32": ["#eff1f5", "#fbfcfe", "#fafbfd", "#f2f6fc", "#e9edf3", "#edeff4", "#edf0f4", "#edf0f5", "#f0f2f5", "#f2f4f8", "#f1f3f6", "#f2f4f7", "#e9ebf0", "var(--color-slate-100)"],
  "#353b46": ["#e4e7ed", "#dce1e8", "#dce1ea", "#dfe4ec", "#e1e5eb", "#e8ecf1", "#e9ecf1", "#eaecf0", "#ebedf1", "#e9ebef", "#e2e6ee", "#dbe1ea", "var(--color-slate-200)"],
  "#4a5260": ["#d3d8e0", "#c6ced9", "#c8d0dd", "#d5d9df", "#d6dae2", "#cbd1da", "#b6bdc8"],
  "#f1f3f6": ["#191d26", "#141c29", "#101827", "#1b202a", "var(--color-slate-950)"],
  "#d7dce4": ["#303643", "#414856", "#454c59", "#495363", "var(--color-slate-700)"],
  "#adb6c4": ["#717885", "#535c6a", "#626c7a", "#657082", "#687080", "#818895", "#697180", "#586170", "#697282", "#68707e", "#666f7d", "#8b939f", "var(--color-slate-600)", "var(--color-gray-600)", "var(--color-gray-500)", "var(--color-slate-500)"],
  "#1b3552": ["#eaf3ff", "#edf4ff", "#f6faff", "var(--color-blue-50)", "#c0dbff", "#e5f0ff", "#e6f0ff", "#e6f1ff", "#ebf4ff", "#eff6ff", "#f2f8ff", "#f5f9ff", "#e7f1ff", "#e2eeff", "#f0f6ff", "#edf5ff"],
  "#422d18": ["#fff0dd", "#fff1c7", "#ffe8a6", "var(--color-amber-50)", "#fff0dc"],
  "#173c2d": ["#e2f6ec", "#d0efde", "var(--color-green-50)", "var(--color-emerald-50)", "#e1f6ed"],
  "#48252f": ["#ffe9ee", "#fff1f2", "var(--color-red-50)", "#ffe9ed", "#ffefef"],
};
const cores = new Map(Object.entries(grupos).flatMap(([escura, claras]) =>
  claras.map(clara => [clara, escura])));
const textos = new Map([
  ["#222b39", "#f1f3f6"], ["#242c39", "#f1f3f6"],
  ["#454d5b", "#d7dce4"], ["#45536a", "#d7dce4"], ["#566274", "#d7dce4"],
  ["#59667a", "#adb6c4"], ["#606976", "#adb6c4"], ["#626b79", "#adb6c4"],
  ["#657081", "#adb6c4"], ["#677284", "#adb6c4"], ["#8a94a4", "#adb6c4"],
  ["#066be0", "#76b6ff"], ["#0964bf", "#76b6ff"], ["#345c90", "#b8d8ff"],
  ["#7948d6", "#d7baff"], ["#a95505", "#ffc379"],
  ["#b32643", "#ff9eb1"], ["#ce303e", "#ff929a"],
  ["#0b885e", "#74dca9"], ["#16815c", "#74dca9"],
  ["#0665cd", "#76b6ff"], ["#075fc5", "#76b6ff"], ["#785419", "#ffc379"],
  ["#975510", "#ffc379"], ["#ba2831", "#ff9eb1"], ["#bd303a", "#ff9eb1"],
  ["#0672ea", "#76b6ff"], ["#086ce1", "#76b6ff"], ["#1269d6", "#76b6ff"],
  ["#bf3854", "#ff9eb1"], ["#cf3039", "#ff929a"], ["#ad5b04", "#ffc379"],
  ["#148654", "#74dca9"], ["#08794c", "#74dca9"],
]);

export default {
  postcssPlugin: "cores-do-tema",
  OnceExit(root) {
    root.walkDecls(decl => {
      const texto = decl.prop === "color" || decl.prop === "-webkit-text-fill-color";
      if (!texto && !/^(background(-color)?|border([\w-]*)?|--color-(surface-\d|border(-hover)?))$/.test(decl.prop)) return;
      decl.value = decl.value.replace(/#[\da-f]{3,8}\b|\bwhite\b|var\(--color-[\w-]+\)/gi, original => {
        const cor = original.toLowerCase();
        if (texto && ["white", "#fff", "#ffffff", "var(--color-white)"].includes(cor)) return original;
        const escura = (texto && textos.get(cor)) || cores.get(cor);
        return escura ? `light-dark(${original}, ${escura})` : original;
      });
    });
  },
};
