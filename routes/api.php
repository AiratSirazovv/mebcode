<?php

declare(strict_types=1);

use App\Http\Controllers\Api\v1\ProjectController;
use Illuminate\Support\Facades\Route;

Route::prefix('v1/')->group(function () {
    Route::prefix('project')->group(function () {
        Route::get('check', [ProjectController::class, 'check']);

        Route::post('upload-model', [ProjectController::class, 'uploadModel']);
    });
});
