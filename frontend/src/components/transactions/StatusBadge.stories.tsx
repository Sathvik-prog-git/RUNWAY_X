import type { Meta, StoryObj } from "@storybook/react";
import StatusBadge from "./StatusBadge.jsx";

const meta: Meta<typeof StatusBadge> = {
  title: "Transactions/StatusBadge",
  component: StatusBadge,
};
export default meta;

type Story = StoryObj<typeof StatusBadge>;
export const Paid: Story = { args: { status: "Paid" } };
export const Pending: Story = { args: { status: "Pending" } };
export const Overdue: Story = { args: { status: "Overdue" } };
