import { Container, Group, Stack, Tabs, Text, Title } from "@mantine/core";

import { ListPage } from "./pages/ListPage";
import { ProductsPage } from "./pages/ProductsPage";

function LeafMark() {
  return (
    <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden fill="none">
      <path
        d="M22 5c-6.5 1-11 4.5-13.5 10.5C6 20 6.5 23 8 24.5c3-1.5 6.5-2 10-5.5C22.5 14.5 23.5 9.5 22 5Z"
        fill="var(--lv-green)"
        opacity="0.85"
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

export function App() {
  return (
    <Container size="lg" py="xl" style={{ width: "100%", maxWidth: 1100 }}>
      <Group gap="sm" align="flex-start" mb="xl">
        <div style={{ marginTop: 4 }}>
          <LeafMark />
        </div>
        <Stack gap={2}>
          <Title order={1} c="var(--lv-text)" style={{ letterSpacing: "-0.02em", lineHeight: 1.15 }}>
            LiquiVerde
          </Title>
          <Text c="dimmed" size="sm">
            Asistente de compra sustentable
          </Text>
        </Stack>
      </Group>

      <Tabs
        defaultValue="productos"
        keepMounted={false}
        color="lvGreen"
        style={{ width: "100%" }}
        classNames={{
          list: "lv-tabs-list",
          tab: "lv-tab",
        }}
      >
        <Tabs.List mb="md">
          <Tabs.Tab value="productos">Productos</Tabs.Tab>
          <Tabs.Tab value="lista">Mi lista</Tabs.Tab>
        </Tabs.List>

        <Tabs.Panel value="productos" pt="xs" style={{ width: "100%" }}>
          <ProductsPage />
        </Tabs.Panel>

        <Tabs.Panel value="lista" pt="xs" style={{ width: "100%" }}>
          <ListPage />
        </Tabs.Panel>
      </Tabs>
    </Container>
  );
}
