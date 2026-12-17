import { Box, Image } from "@mantine/core";

/** Miniatura OFF sobre fondo beige; si no hay URL, deja el recuadro vacío. */
export function ProductThumb({
  url,
  alt,
  size = 96,
}: {
  url: string | null | undefined;
  alt: string;
  size?: number;
}) {
  return (
    <Box
      style={{
        width: size,
        height: size,
        flexShrink: 0,
        borderRadius: 14,
        background: "#F3EEE3",
        border: "1px solid var(--lv-border)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        overflow: "hidden",
        padding: 6,
      }}
    >
      {url ? (
        <Image
          src={url}
          alt={alt}
          w="100%"
          h="100%"
          fit="contain"
          fallbackSrc="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'/%3E"
        />
      ) : null}
    </Box>
  );
}
