import { Box, Image } from "@mantine/core";
import { useEffect, useState } from "react";

function LeafPlaceholder({ size }: { size: number }) {
  const icon = Math.max(22, Math.round(size * 0.42));
  return (
    <svg width={icon} height={icon} viewBox="0 0 28 28" aria-hidden fill="none">
      <path
        d="M22 5c-6.5 1-11 4.5-13.5 10.5C6 20 6.5 23 8 24.5c3-1.5 6.5-2 10-5.5C22.5 14.5 23.5 9.5 22 5Z"
        fill="var(--lv-green)"
        opacity="0.75"
      />
      <path
        d="M9 23.5c3.5-4 7-7.5 13.5-10"
        stroke="var(--lv-green-soft)"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
    </svg>
  );
}

/** Miniatura local (o remota); si falta o falla la carga, hoja sobre fondo beige. */
export function ProductThumb({
  url,
  alt,
  size = 96,
}: {
  url: string | null | undefined;
  alt: string;
  size?: number;
}) {
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    setFailed(false);
  }, [url]);
  const showImage = Boolean(url) && !failed;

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
        padding: showImage ? 6 : 0,
      }}
    >
      {showImage ? (
        <Image
          src={url!}
          alt={alt}
          w="100%"
          h="100%"
          fit="contain"
          onError={() => setFailed(true)}
        />
      ) : (
        <LeafPlaceholder size={size} />
      )}
    </Box>
  );
}
