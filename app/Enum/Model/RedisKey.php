<?php

declare(strict_types=1);

namespace App\Enum\Model;

enum RedisKey: string
{
    case KeyModelStatus = 'model:status:';

    case QueueBazis = 'model:bazis';
    case QueueSaver = 'model:saver';
}
