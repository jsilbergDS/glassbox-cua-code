<?php

use Illuminate\Support\Facades\Route;

Route::get('/transactions', [TransactionController::class, 'index']);
Route::post('/transactions/{id}/split', [TransactionController::class, 'split']);
