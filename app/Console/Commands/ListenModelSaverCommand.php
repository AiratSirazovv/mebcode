<?php

declare(strict_types=1);

namespace App\Console\Commands;

use App\Enum\Model\RedisKey;
use App\Enum\ModelStatus;
use App\Repository\ProjectRepository;
use Illuminate\Console\Attributes\Description;
use Illuminate\Console\Attributes\Signature;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\Redis;
use Psr\Log\LoggerInterface;

#[Signature('app:listen-model-saver')]
#[Description('Listen model:saver Redis queue')]
class ListenModelSaverCommand extends Command
{
    public function __construct(
        private readonly ProjectRepository $projectRepository,
        private readonly LoggerInterface $logger,
    ) {
        parent::__construct();
    }

    /**
     * Execute the console command.
     */
    public function handle(): int
    {
        $queue = RedisKey::QueueSaver->value;

        $this->info("worker started, listening {$queue}");

        while (true) {
            try {
                $raw = Redis::brPop($queue, 5);
            } catch (\Throwable $e) {
                $this->error("redis error: {$e->getMessage()}; retry in 2s");
                sleep(2);
                continue;
            }

            if (!isset($raw[1])) {
                continue;
            }

            $payload = json_decode($raw[1], true);
            if (!$payload) {
                continue;
            }

            $this->handleProject($payload['id']);
        }

        return self::SUCCESS;
    }

    private function handleProject(string $id): void
    {
        $project = $this->projectRepository->findById($id);
        if (!$project) {
            $this->logger->error('ListenModelSaverCommand: Project not found: ' . $id);
            return;
        }

        $this->projectRepository->updateStatus($project, ModelStatus::Converted);

        $keyStatus = RedisKey::KeyModelStatus->value . $id;
        Redis::del($keyStatus);
    }
}
