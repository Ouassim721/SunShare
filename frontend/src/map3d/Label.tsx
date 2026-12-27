import { useEffect, useMemo } from "react";
import { CanvasTexture, type Color, SRGBColorSpace } from "three";

interface Props {
  text: string;
  at: [number, number, number];
  ink: Color;
  back: Color;
  size?: number;
}

/** Étiquette toujours tournée vers le lecteur : texte sur pastille, lisible de jour comme de nuit. */
export function Label({ text, at, ink, back, size = 0.42 }: Props) {
  const [texture, ratio] = useMemo(() => {
    const canvas = document.createElement("canvas");
    const pen = canvas.getContext("2d")!;
    const font = '600 44px "Segoe UI", system-ui, sans-serif';
    pen.font = font;
    canvas.width = Math.ceil(pen.measureText(text).width) + 40;
    canvas.height = 64;
    pen.font = font;
    pen.fillStyle = `#${back.getHexString()}`;
    pen.beginPath();
    pen.roundRect(0, 0, canvas.width, canvas.height, 20);
    pen.fill();
    pen.fillStyle = `#${ink.getHexString()}`;
    pen.textBaseline = "middle";
    pen.fillText(text, 20, 34);
    const image = new CanvasTexture(canvas);
    image.colorSpace = SRGBColorSpace;
    return [image, canvas.width / canvas.height];
  }, [back, ink, text]);
  useEffect(() => () => texture.dispose(), [texture]);
  return (
    <sprite position={at} scale={[size * ratio, size, 1]} renderOrder={5}>
      <spriteMaterial map={texture} depthTest={false} toneMapped={false} />
    </sprite>
  );
}
