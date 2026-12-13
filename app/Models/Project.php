<?php

declare(strict_types=1);

namespace App\Models;

use App\Repository\ProjectRepository;
use Illuminate\Database\Eloquent\Casts\Attribute;
use Illuminate\Database\Eloquent\Concerns\HasUlids;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Support\Carbon;

/**
 * @property string $id
 * @property string $name
 * @property string|null $model_file_original_name
 * @property string|null $model_file_path
 * @property string $status
 * @property Carbon $created_at
 * @property Carbon $updated_at
 * @property-read string|null $model_basename
 * @property-read string|null $model_just_name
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
        'status',
    ];

    protected function modelBasename(): Attribute
    {
        $getter = function (mixed $_, array $attributes) {
            return isset($attributes['model_file_path'])
                ? basename($attributes['model_file_path'])
                : null;
        };

        return Attribute::make(
            get: $getter,
        );
    }

    protected function modelJustName(): Attribute
    {
        $getter = function (mixed $_, array $attributes) {
            if (!isset($attributes['model_file_path'])) {
                return null;
            }

            return pathinfo(
                $attributes['model_file_path'],
                PATHINFO_FILENAME
            );
        };

        return Attribute::make(
            get: $getter,
        );
    }
}
