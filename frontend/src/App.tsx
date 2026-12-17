import { Container, Tabs, Text, Title } from "@mantine/core";

import { ListPage } from "./pages/ListPage";
import { ProductsPage } from "./pages/ProductsPage";

export function App() {
  return (
    <Container size="lg" py="lg" style={{ width: "100%", maxWidth: 1100 }}>
      <Title order={1} mb={4}>
        LiquiVerde
      </Title>
      <Text c="dimmed" mb="lg">
        Asistente de compra sustentable
      </Text>

      {/* Ambos paneles con width 100% para que el margen no cambie al cambiar de tab. */}
      <Tabs defaultValue="productos" keepMounted={false} style={{ width: "100%" }}>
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
