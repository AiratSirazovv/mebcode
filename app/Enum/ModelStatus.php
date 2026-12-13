<?php

declare(strict_types=1);

namespace App\Enum;

enum ModelStatus: string
{
    case Queued = 'queued';
    case Converted = 'converted';
}
