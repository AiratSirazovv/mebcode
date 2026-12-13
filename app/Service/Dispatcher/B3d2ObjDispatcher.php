<?php

declare(strict_types=1);

namespace App\Service\Dispatcher;

use App\Enum\Model\RedisKey;
use App\Enum\ModelConvertStage;
use App\Enum\ModelStatus;
use App\Models\Project;
use Illuminate\Support\Facades\Redis;

class B3d2ObjDispatcher
{
    /**
     * @throws \JsonException
     */
    public function dispatch(Project $project): void
    {
        Redis::transaction(function (\Redis $tx) use ($project) {
            $id = $project->id;

            $keyStatus = RedisKey::KeyModelStatus->value . $id;
            $tx->hMset($keyStatus, [
                'stage' => ModelConvertStage::Bazis->value,
                'status' => ModelStatus::Queued->value,
            ]);

            $payload = $this->getPayload($project);
            $tx->lPush(RedisKey::QueueBazis->value, $payload);
        });
    }

    /**
     * @throws \JsonException
     */
    private function getPayload(Project $project): string
    {
        $payload = [
            'id' => $project->id,
            'fileName' => $project->model_basename,
            'transFileName' => $project->model_just_name,
            'ts' => time(),
        ];

        return \json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_THROW_ON_ERROR);
    }
}
