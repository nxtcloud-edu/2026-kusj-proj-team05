import {
  BatchWriteCommand,
  DeleteCommand,
  DynamoDBDocumentClient,
  PutCommand,
  ScanCommand,
  ScanCommandInput,
} from "@aws-sdk/lib-dynamodb";
import { Entry, LeaderboardStore } from "../leaderboard.interface";

type Sender = Pick<DynamoDBDocumentClient, "send">;

export class DynamoStore implements LeaderboardStore {
  constructor(
    private readonly client: Sender,
    private readonly table: string,
  ) {}

  private async scan(
    input: Partial<ScanCommandInput> = {},
  ): Promise<Record<string, unknown>[]> {
    const items: Record<string, unknown>[] = [];
    let start: Record<string, unknown> | undefined;
    do {
      const page = await this.client.send(
        new ScanCommand({
          TableName: this.table,
          ExclusiveStartKey: start,
          ...input,
        }),
      );
      items.push(...(page.Items ?? []));
      start = page.LastEvaluatedKey;
    } while (start);
    return items;
  }

  async load(): Promise<Entry[]> {
    return (await this.scan()) as unknown as Entry[];
  }

  async put(entry: Entry): Promise<void> {
    await this.client.send(
      new PutCommand({ TableName: this.table, Item: entry }),
    );
  }

  async delete(id: string): Promise<void> {
    await this.client.send(
      new DeleteCommand({ TableName: this.table, Key: { id } }),
    );
  }

  async clear(): Promise<void> {
    const ids = (await this.scan({ ProjectionExpression: "id" })).map(
      (item) => item.id as string,
    );
    for (let i = 0; i < ids.length; i += 25) {
      let requests = ids
        .slice(i, i + 25)
        .map((id) => ({ DeleteRequest: { Key: { id } } }));
      while (requests.length) {
        const result = await this.client.send(
          new BatchWriteCommand({ RequestItems: { [this.table]: requests } }),
        );
        requests = (result.UnprocessedItems?.[this.table] ??
          []) as typeof requests;
      }
    }
  }
}
