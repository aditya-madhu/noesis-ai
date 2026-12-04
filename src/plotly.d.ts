declare module "plotly.js-basic-dist-min" {
  export function react(
    node: HTMLElement,
    data: object[],
    layout: object,
    config: object,
  ): Promise<void>;
  export function purge(node: HTMLElement): void;
}
