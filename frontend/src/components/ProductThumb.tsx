import { Image } from "@mantine/core";

/** Miniatura OFF si hay `image_url`; si no, no ocupa espacio. */
export function ProductThumb({
  url,
  alt,
  size = 56,
}: {
  url: string | null | undefined;
  alt: string;
  size?: number;
}) {
  if (!url) return null;
  return (
    <Image
      src={url}
      alt={alt}
      w={size}
      h={size}
      fit="contain"
      radius="sm"
      fallbackSrc="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'/%3E"
      style={{ flexShrink: 0, background: "var(--mantine-color-gray-1)" }}
    />
  );
}
