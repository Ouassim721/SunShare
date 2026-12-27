import { memo, useEffect, useMemo } from "react";
import { useThree } from "@react-three/fiber";
import { CanvasTexture, type Color, LinearFilter, LinearMipmapLinearFilter, MathUtils, type PerspectiveCamera, SRGBColorSpace } from "three";

interface Props {
  text: string;
  at: [number, number, number];
  ink: Color;
  back: Color;
  px?: number; // hauteur à l'écran : la même de près et de loin
  world?: number; // ou hauteur dans la scène, pour un très grand quartier
  name?: boolean; // simple nom : fond léger, l'œil va d'abord aux alertes
  behind?: boolean; // caché par les murs qui passent devant
}

/** Étiquette toujours tournée vers le lecteur : texte sur pastille, lisible de jour comme de nuit. */
export const Label = memo(function Label({ text, at, ink, back, px = 22, world, name = false, behind = false }: Props) {
  const [texture, ratio] = useMemo(() => {
    const canvas = document.createElement("canvas");
    const pen = canvas.getContext("2d")!;
    const font = '600 60px "Segoe UI", system-ui, sans-serif';
    pen.font = font;
    canvas.width = Math.ceil(pen.measureText(text).width) + 56;
    canvas.height = 92;
    pen.font = font;
    pen.fillStyle = `#${back.getHexString()}`;
    pen.globalAlpha = name ? 0.85 : 1;
    pen.beginPath();
    pen.roundRect(2, 2, canvas.width - 4, canvas.height - 4, 44);
    pen.fill();
    pen.globalAlpha = 1;
    pen.fillStyle = `#${ink.getHexString()}`;
    pen.textBaseline = "middle";
    pen.fillText(text, 28, 48);
    const image = new CanvasTexture(canvas);
    image.colorSpace = SRGBColorSpace;
    image.minFilter = LinearMipmapLinearFilter;
    image.magFilter = LinearFilter;
    image.anisotropy = 4;
    return [image, canvas.width / canvas.height];
  }, [back, ink, name, text]);
  useEffect(() => () => texture.dispose(), [texture]);
  const height = useThree((s) => s.size.height);
  const fov = useThree((s) => (s.camera as PerspectiveCamera).fov);
  const size = world ?? (2 * Math.tan(MathUtils.degToRad(fov / 2)) * px) / height;
  return (
    <sprite position={at} scale={[size * ratio, size, 1]} renderOrder={5}>
      <spriteMaterial map={texture} depthTest={behind} depthWrite={false} sizeAttenuation={world !== undefined} toneMapped={false} />
    </sprite>
  );
});
