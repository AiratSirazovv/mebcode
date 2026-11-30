<?php

declare(strict_types=1);

namespace App\Console\Commands;

use Illuminate\Console\Attributes\Description;
use Illuminate\Console\Attributes\Signature;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\Redis;

#[Signature('app:listen-model-saver')]
#[Description('Listen model:saver Redis queue')]
class ListenModelSaverCommand extends Command
{
    private const string QUEUE_MODEL_SAVER = 'model:saver';

    /**
     * Execute the console command.
     */
    public function handle(): int
    {
        $queue = self::QUEUE_MODEL_SAVER;

        $this->info("worker started, listening {$queue}");

        while (true) {
            try {
                $raw = Redis::brPop($queue, 5);
            } catch (\Throwable $e) {
                $this->error("redis error: {$e->getMessage()}; retry in 2s");
                sleep(2);
                continue;
            }

            if (null === $raw) {
                continue;
            }

            dump($raw);
        }

        return self::SUCCESS;
    }
}
