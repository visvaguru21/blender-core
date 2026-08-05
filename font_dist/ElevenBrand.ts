export type ElevenBrandId =
  | "B"
  | "A";

export type ElevenBrandKey =
  | "B"
  | "A";

export enum ElevenBrand {
  B = "B",
  A = "A",
}

export const ELEVEN_BRAND_CODEPOINTS: { [key in ElevenBrand]: string } = {
  [ElevenBrand.B]: "61697",
  [ElevenBrand.A]: "61698",
};
