// The home page's traced saying: the same tree as on its own page, read from the pinned dataset.
import { readJson } from "./dom.js";
import { mountStory } from "./story.js";
import { reader } from "./dataset.js";
import "./glossary.js";

const root = document.body.dataset.root;
const section = document.querySelector("[data-home-story]");
if (section) {
  const data = document.body.hasAttribute("data-pinned")
    ? reader("story", Number(section.dataset.key))
    : readJson(`${root}reports/${section.dataset.url}/story.json.gz`);
  mountStory(section, root, data).catch(() => {
    section.querySelector("[data-story-canvas]").textContent = "The tree could not be drawn here. Open the saying to see it.";
  });
}
