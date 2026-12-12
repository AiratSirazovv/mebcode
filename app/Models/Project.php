<?php

declare(strict_types=1);

namespace App\Models;

use App\Repository\ProjectRepository;
use Illuminate\Database\Eloquent\Concerns\HasUlids;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Support\Carbon;

/**
 * @property string $id
 * @property string $name
 * @property string|null $model_file_original_name
 * @property string|null $model_file_path
 * @property Carbon $created_at
 * @property Carbon $updated_at
 *
 * @see ProjectRepository
 */
class Project extends Model
{
    use HasUlids;

    /** @var string[] */
    protected $fillable = [
        'name',
        'model_file_original_name',
        'model_file_path',
    ];
}
