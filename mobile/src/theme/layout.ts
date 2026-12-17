import { Dimensions } from "react-native";

/** Caps content width on tablets/large phones so forms and cards don't stretch
 * edge-to-edge; stays full-width (minus padding) on normal phone screens. */
export function getContentMaxWidth(): number {
  const { width } = Dimensions.get("window");
  return Math.min(width, 480);
}
