# Nexus

Nexus adds a theme and an agent dashboard to BB. Open **Nexus fleet** to see threads grouped by project. Select a card to open its thread. A successful turn shows **Completed** until BB marks it as read. Cards show provider quotas when the thread’s host reports them.

```sh
bb plugin install git:https://github.com/karma-git/quiet-llama.git@main --plugin nexus
bb theme set plugin:nexus:nexus
```

To create a palette, open **Nexus fleet → Theme settings**, enter an unused name, and choose a dark-mode accent and background. **Save and apply palette** writes the theme to the directory reported by `bb theme dir` and activates it. The light palette inherits the Nexus preset. You can switch between saved palettes in **Appearance**.

Each client has separate controls for glow, glass, motion, cityscape, implants, and navigation icons. The system’s reduced-motion preference disables the pulse animation. Turn off **Cityscape** and **Implants** to hide the decorative chat banner. To restore your previous appearance, select your old theme and disable Nexus.

For local development, run `npm ci`, `npm run check`, and `npm run build` in this directory.
